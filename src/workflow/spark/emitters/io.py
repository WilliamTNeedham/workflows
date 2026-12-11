# docs/spark/emitters.md
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path, PurePath, PurePosixPath
from urllib.parse import urlsplit

import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.tool import Context
from workflow.spark.code import Doc, Statement, Text, call, chain, items, join, method, py
from workflow.spark.emitters.common import LAKEHOUSE, STEP, WINDOW, block, casts, function, with_columns
from workflow.spark.expr import code, col, f, lit
from workflow.spark.notebook import Step
from workflow.spark.patterns import java
from workflow.spark.types import ddl
from workflow.tools import api_input, csv_options, formats, output_data
from workflow.tools.input_data import is_pattern, locate

PANDAS = "import pandas as pd"
REQUESTS = "import requests"
JSON = "import json"
OS = "import os"
GLOB = "import glob"
DATES = "from datetime import date, datetime"
SPARK_QUOTES: dict[str, str] = {"double": '"', "single": "'", "none": ""}
SPARK_WRITES: dict[str, str] = {formats.CSV: "csv", formats.PARQUET: "parquet", formats.JSON_LINES: "json"}
MODES: dict[str, str] = {"overwrite": "overwrite", "append": "append", "fail": "errorifexists"}
FILE_TOOLS = ("import shutil", "from notebookutils import mssparkutils")
SINGLE_FILE = (("write_single_file", "place_part"), FILE_TOOLS)
FILE_PER_VALUE = (("write_file_per_value", "place_part"), FILE_TOOLS + ("import os", "from urllib.parse import unquote"))
PARQUET_CODECS: dict[str, str] = {"uncompressed": "none"}
PANDAS_QUOTING: dict[str, str] = {"necessary": "0", "always": "1", "non_numeric": "2", "never": "3"}
TABLE_STYLES: dict[str, str] = {"light": "TableStyleLight9", "medium": "TableStyleMedium2", "dark": "TableStyleDark9"}
UNSAFE_NAME = r'[<>:"/\\|?*\x00-\x1f]'


def local(parameter: str) -> str:
    return py(LAKEHOUSE) + " + " + parameter


def dug(path: str) -> str:
    return "".join("[" + (part if part.isdigit() else py(part)) + "]" for part in path.split(".") if part.strip())


def source_format(step: Step, text: str) -> str:
    chosen = str(step.config["format"])
    if chosen != formats.AUTO:
        return chosen
    found = str(step.tool.state(step.config, Context(step.base)).values.get("format", ""))
    if found:
        return found
    shown = PurePosixPath(urlsplit(text).path) if formats.is_web(text) else PurePath(text)
    return formats.detect(shown, chosen)


def is_many(step: Step, text: str) -> bool:
    return not formats.is_web(text) and (is_pattern(text) or (step.base / text).is_dir() or Path(text).is_dir())


def spark_path(step: Step, text: str) -> str:
    target = text
    if not is_pattern(text) and ((step.base / text).is_dir() or Path(text).is_dir()) and not bool(step.config["subfolders"]):
        target = text.rstrip("/\\") + "/*"
    return step.path("path", target)


def sample_of(step: Step, text: str) -> str:
    found = locate(step.config, Context(step.base), text)
    return csv_options.sample_text(found.files[0], str(step.config["encoding"])) if found.files else ""


def multiline(sample: str) -> bool:
    return any(line.count('"') % 2 == 1 for line in sample.splitlines()[:-1])


def csv_options_for(step: Step, sample: str) -> tuple[dict[str, object], str]:
    config = step.config
    quote_key = str(config["quote"])
    quote = csv_options.QUOTES.get(quote_key, '"')
    mark = csv_options.separator(config, sample, quote)
    if bool(config["decimal_comma"]) and mark == ",":
        raise EngineError("decimal_comma_delimiter")
    options: dict[str, object] = {}
    if mark != ",":
        options["sep"] = mark
    if quote_key == "double":
        options["escape"] = '"'
        if multiline(sample):
            options["multiLine"] = True
    else:
        options["quote"] = SPARK_QUOTES.get(quote_key, '"')
    encoding = str(config["encoding"])
    if encoding not in (csv_options.UTF8, csv_options.LOSSY):
        options["encoding"] = encoding
    markers = csv_options.null_markers(config["null_values"]) or []
    if len(markers) == 1:
        options["nullValue"] = markers[0]
    if not (bool(config["ignore_errors"]) or bool(config["truncate_ragged"])):
        options["mode"] = "FAILFAST"
    return options, mark


def text_columns(step: Step, schema: pl.Schema) -> bool:
    markers = csv_options.null_markers(step.config["null_values"]) or []
    return bool(step.config["decimal_comma"]) or len(markers) > 1


def typed(step: Step, reader: Doc, schema: pl.Schema) -> Doc:
    ops: list[Doc] = []
    markers = csv_options.null_markers(step.config["null_values"]) or []
    if len(markers) > 1:
        ops.append(method("replace", py(markers), "None"))
    pairs = []
    for name, value in casts(schema):
        if bool(step.config["decimal_comma"]) and schema[name].is_float():
            value = f("regexp_replace", col(name), py(","), py(".")).cast("double")
        pairs.append((name, value))
    if pairs:
        ops.append(with_columns(pairs))
    return chain(reader, *ops) if ops else reader


def csv_reader(step: Step, source: Doc, sample: str, schema: pl.Schema, extra: dict[str, str]) -> Doc:
    config = step.config
    options, _ = csv_options_for(step, sample)
    textual = text_columns(step, schema)
    read_schema = pl.Schema({name: pl.String for name in schema}) if textual else schema
    comment = str(config["comment"])
    header = bool(config["header"])
    skipped = int(config["skip_rows"]) + int(config["skip_after_header"])
    if skipped or len(comment) > 1:
        reader = csv_lines(step, source, read_schema, options, extra)
    else:
        if comment:
            options["comment"] = comment
        named = {key: py(value) for key, value in options.items()}
        reader = call("spark.read.csv", source, schema=py(ddl(read_schema)), header=py(header), **named, **extra)
    return typed(step, reader, schema) if textual else reader


def csv_lines(step: Step, source: Doc, schema: pl.Schema, options: dict[str, object], extra: dict[str, str]) -> Doc:
    config = step.config
    step.need(WINDOW)
    first = int(config["skip_rows"]) + (1 if bool(config["header"]) else 0) + int(config["skip_after_header"])
    comment = str(config["comment"])
    in_file = join(call("Window.partitionBy", py("_metadata.file_path")), method("orderBy", "F.monotonically_increasing_id()"))
    ops: list[Doc] = []
    if comment:
        ops.append(method("filter", join("~", col("value").method("startswith", py(comment)).doc)))
    ops.append(method("withColumn", py("line"), join("F.row_number().over(", in_file, ")")))
    ops.append(method("filter", join(col("line").doc, " > ", str(first))))
    parsing = {key: value for key, value in options.items() if key not in ("multiLine", "mode")}
    ops.append(method("select", f("from_csv", col("value"), py(ddl(schema)), py(parsing)).alias("row").doc))
    ops.append(method("select", py("row.*")))
    return chain(call("spark.read.text", source, **extra), *ops)


def read_file(step: Step) -> None:
    config = step.config
    text = step.require("path")
    kind = source_format(step, text)
    schema = step.out_schema("out")
    label = str(config["file_name_column"]).strip() if bool(config["add_file_name"]) else ""
    body = pl.Schema({name: dtype for name, dtype in schema.items() if name != label})
    limit = int(config["max_rows"])
    ops: list[Doc] = []
    if formats.is_web(text):
        made = web_reader(step, text, kind, body)
        if label:
            ops.append(method("select", lit(PurePosixPath(urlsplit(text).path).name).alias(label).doc, py("*")))
    elif kind in (formats.EXCEL, formats.ARROW):
        made = pandas_reader(step, text, kind, schema, label)
    else:
        made = spark_reader(step, text, kind, body)
        if label:
            ops.append(method("select", code(call("F.col", py("_metadata.file_name"))).alias(label).doc, py("*")))
    if limit > 0:
        ops.append(method("limit", str(limit)))
    step.set("out", chain(made, *ops) if ops else made)


def spark_reader(step: Step, text: str, kind: str, schema: pl.Schema) -> Doc:
    source = Text(spark_path(step, text))
    extra: dict[str, str] = {"recursiveFileLookup": "True"} if bool(step.config["subfolders"]) and is_many(step, text) else {}
    match kind:
        case formats.CSV:
            return csv_reader(step, source, sample_of(step, text), schema, extra)
        case formats.PARQUET:
            return call("spark.read.parquet", source, **extra)
        case formats.JSON_LINES:
            return call("spark.read.json", source, schema=py(ddl(schema)), **extra)
        case formats.JSON:
            records = str(step.config["records_path"]).strip()
            if records:
                return json_records(step, text, records, schema)
            return call("spark.read.json", source, schema=py(ddl(schema)), multiLine="True", **extra)
    raise EngineError("unknown_format", path=text, format=kind)


def files_loop(step: Step, text: str) -> str:
    step.need(GLOB)
    written = PurePosixPath(text.replace("\\", "/").rstrip("/"))
    root, name = (written.parent, written.name) if is_pattern(text) else (written, "*")
    if bool(step.config["subfolders"]):
        return "sorted(glob.glob(" + local(step.path("path", str(root / "**" / name))) + ", recursive=True))"
    return "sorted(glob.glob(" + local(step.path("path", str(root / name))) + "))"


def json_records(step: Step, text: str, records: str, schema: pl.Schema) -> Doc:
    step.need(JSON)
    reader = step.function("read")
    body = ["found = []"]
    if is_many(step, text):
        body.append("for path in " + files_loop(step, text) + ":")
        indent = STEP
    else:
        body.append("path = " + local(step.path("path", text)))
        indent = ""
    body.append(indent + "with open(path, encoding=\"utf-8\") as file:")
    body.append(indent + STEP + "page = json.load(file)" + dug(records))
    body.append(indent + "found.extend(page if isinstance(page, list) else [page])")
    body.append("return found")
    block(step, function(reader, "", body))
    return records_frame(reader + "()", schema)


def records_frame(source: str, schema: pl.Schema) -> Doc:
    rows = "[json.dumps(record) for record in " + source + "]"
    if schema.names() == ["value"]:
        rows = '[json.dumps(record if isinstance(record, dict) else {"value": record}) for record in ' + source + "]"
    return call("spark.read.json", call("spark.sparkContext.parallelize", rows), schema=py(ddl(schema)))


def excel_read(step: Step, location: str, names: list[str]) -> list[str]:
    config = step.config
    table = str(config["table"]).strip()
    if table:
        step.need("import openpyxl")
        return [
            "book = openpyxl.load_workbook(" + location + ", data_only=True)",
            "sheet, cells = next((sheet, sheet.tables[" + py(table) + "].ref) for sheet in book.worksheets if " + py(table) + " in sheet.tables)",
            "rows = [[\"\" if cell.value is None else str(cell.value) for cell in row] for row in sheet[cells]]",
            "part = pd.DataFrame(rows[1:], columns=rows[0])",
        ]
    options = ["sheet_name=" + ("None" if bool(config["all_sheets"]) else py(str(config["sheet"]).strip() or 0))]
    if not bool(config["header"]):
        options += ["header=None", "names=" + py(names)]
    if int(config["skip_rows"]):
        options.append("skiprows=" + str(int(config["skip_rows"])))
    if str(config["excel_columns"]).strip():
        options.append("usecols=" + py(str(config["excel_columns"]).replace(" ", "")))
    options += ["dtype=str", "keep_default_na=False"]
    read = "pd.read_excel(" + location + ", " + ", ".join(options) + ")"
    if not bool(config["all_sheets"]):
        return ["part = " + read]
    column = str(config["sheet_column"]).strip()
    if not column:
        return ["part = pd.concat(" + read + ".values(), ignore_index=True)"]
    return [
        "sheets = " + read,
        "part = pd.concat([sheet.assign(**{" + py(column) + ": name}) for name, sheet in sheets.items()], ignore_index=True)",
    ]


def pandas_reader(step: Step, text: str, kind: str, schema: pl.Schema, label: str) -> Doc:
    step.need(PANDAS)
    reader = step.function("read")
    ordered = schema.names()
    names = [name for name in ordered if name != label and name != str(step.config["sheet_column"]).strip()]
    body: list[str] = []
    if is_many(step, text):
        body.append("parts = []")
        body.append("for path in " + files_loop(step, text) + ":")
        inner = excel_read(step, "path", names) if kind == formats.EXCEL else ["part = pd.read_feather(path)"]
        if label:
            step.need(OS)
            inner.append("part = part.assign(**{" + py(label) + ": os.path.basename(path)})")
        inner.append("parts.append(part)")
        body += [STEP + line for line in inner]
        body.append("table = pd.concat(parts, ignore_index=True)")
    else:
        location = local(step.path("path", text))
        inner = excel_read(step, location, names) if kind == formats.EXCEL else ["part = pd.read_feather(" + location + ")"]
        if label:
            inner.append("part = part.assign(**{" + py(label) + ": " + py(Path(text).name) + "})")
        body += inner
        body.append("table = part")
    if kind == formats.ARROW:
        body.append("return table[" + py(ordered) + "]")
        block(step, function(reader, "", body))
        return call("spark.createDataFrame", reader + "()")
    body.append("return table[" + py(ordered) + "]")
    block(step, function(reader, "", body))
    strings = pl.Schema({name: pl.String for name in ordered})
    converted = casts(schema)
    ops: list[Doc] = [method("replace", py(""), "None")]
    if converted:
        ops.append(with_columns(converted))
    return chain(call("spark.createDataFrame", reader + "()", schema=py(ddl(strings))), *ops)


def web_reader(step: Step, text: str, kind: str, schema: pl.Schema) -> Doc:
    step.need(REQUESTS)
    download = step.function("download")
    block(
        step,
        function(
            download,
            "",
            ["response = requests.get(" + step.path("path", text) + ", timeout=60)", "response.raise_for_status()", "return response"],
        ),
    )
    match kind:
        case formats.CSV:
            return web_csv(step, download, schema)
        case formats.JSON_LINES:
            lines = call("spark.sparkContext.parallelize", download + "().text.splitlines()")
            return call("spark.read.json", lines, schema=py(ddl(schema)))
        case formats.JSON:
            step.need(JSON)
            records = str(step.config["records_path"]).strip()
            page = step.local("page")
            step.code.assign(page, download + "().json()" + dug(records))
            return records_frame("(" + page + " if isinstance(" + page + ", list) else [" + page + "])", schema)
    step.need(PANDAS)
    step.need("import io")
    data = "io.BytesIO(" + download + "().content)"
    if kind == formats.PARQUET:
        return call("spark.createDataFrame", "pd.read_parquet(" + data + ")")
    if kind == formats.ARROW:
        return call("spark.createDataFrame", "pd.read_feather(" + data + ")")
    reader = step.function("read")
    body = excel_read(step, data, schema.names()) + ["return part"]
    block(step, function(reader, "", body))
    strings = pl.Schema({name: pl.String for name in schema})
    converted = casts(schema)
    ops: list[Doc] = [method("replace", py(""), "None")]
    if converted:
        ops.append(with_columns(converted))
    return chain(call("spark.createDataFrame", reader + "()", schema=py(ddl(strings))), *ops)


def web_csv(step: Step, download: str, schema: pl.Schema) -> Doc:
    config = step.config
    options, _ = csv_options_for(step, "")
    textual = text_columns(step, schema)
    read_schema = pl.Schema({name: pl.String for name in schema}) if textual else schema
    skip = int(config["skip_rows"])
    after = int(config["skip_after_header"])
    comment = str(config["comment"])
    source = download + "().text.splitlines()"
    if skip or after or comment:
        lines = step.local("lines")
        kept = "[line for line in " + source + "[" + str(skip) + ":]" + (" if not line.startswith(" + py(comment) + ")" if comment else "") + "]"
        step.code.assign(lines, kept)
        if after and bool(config["header"]):
            step.code.assign(lines, lines + "[:1] + " + lines + "[" + str(1 + after) + ":]")
        source = lines
    options.pop("multiLine", None)
    named = {key: py(value) for key, value in options.items()}
    rows = call("spark.sparkContext.parallelize", source)
    reader = call("spark.read.csv", rows, schema=py(ddl(read_schema)), header=py(bool(config["header"])), **named)
    return typed(step, reader, schema) if textual else reader


def python_value(value: object, step: Step) -> str:
    match value:
        case bool() | None:
            return py(value)
        case datetime():
            step.need(DATES)
            parts = [value.year, value.month, value.day, value.hour, value.minute, value.second]
            if value.microsecond:
                parts.append(value.microsecond)
            return "datetime(" + ", ".join(str(part) for part in parts) + ")"
        case date():
            step.need(DATES)
            return "date(" + str(value.year) + ", " + str(value.month) + ", " + str(value.day) + ")"
        case time():
            return py(value.isoformat())
        case Decimal():
            return py(float(value))
        case list():
            return "[" + ", ".join(python_value(item, step) for item in value) + "]"
        case dict():
            return "{" + ", ".join(py(key) + ": " + python_value(item, step) for key, item in value.items()) + "}"
    return py(value)


def enter_data(step: Step) -> None:
    step.require("data")
    frame = step.results["out"].collect()
    rows = [Text("(" + ", ".join(python_value(value, step) for value in row) + ("," if len(row) == 1 else "") + ")") for row in frame.iter_rows()]
    step.set("out", call("spark.createDataFrame", items(rows), schema=py(ddl(step.out_schema("out")))))


def web_api(step: Step) -> None:
    config = step.config
    url = step.require("url")
    step.need(REQUESTS)
    step.need(JSON)
    method_name = str(config["method"])
    body = str(config["body"]) if method_name == api_input.POST else ""
    style = str(config["paging"])
    pages = max(1, int(config["max_pages"])) if style != api_input.ONE_PAGE else 1
    pause = max(0, int(config["pause"]))
    retries = max(0, int(config["retries"]))
    timeout = str(max(1, int(config["timeout"])))
    name = str(config["page_param"]).strip()
    if style in (api_input.NEXT_URL, api_input.CURSOR):
        step.require("next_path")
    if style in (api_input.CURSOR, api_input.PAGE_NUMBER, api_input.OFFSET):
        step.require("page_param")
    headers = api_input.request_headers(config["headers"], body, str(config["body_type"]))
    named = {key.lower() for key in headers}
    lines = ["session = requests.Session()"]
    if retries:
        step.need("from requests.adapters import HTTPAdapter, Retry")
        retry = call("Retry", total=str(retries), backoff_factor="0.3", status_forcelist="[429, 500, 502, 503, 504]", allowed_methods="None")
        lines += Statement("retry", retry).render().split("\n")
        lines += ["adapter = HTTPAdapter(max_retries=retry)", 'session.mount("https://", adapter)', 'session.mount("http://", adapter)']
    lines.append("headers = " + py(headers))
    pairs = [list(pair) for pair in api_input.pairs(config["params"])]
    asked = bool(pairs) or str(config["auth"]) == api_input.KEY_QUERY or style in (api_input.CURSOR, api_input.PAGE_NUMBER, api_input.OFFSET)
    options = ["headers=headers", "timeout=" + timeout]
    if asked:
        lines.append("params = " + py(pairs))
        options.insert(0, "params=params")
    if not bool(config["verify_ssl"]):
        options.append("verify=False")
    if body.strip():
        options.append("data=" + py(body) + ".encode()")
    auth = str(config["auth"])
    if auth == api_input.BEARER and "authorization" not in named:
        lines.append('headers["Authorization"] = "Bearer " + ' + step.parameter("token", str(config["token"]).strip()))
    elif auth == api_input.BASIC:
        options.append("auth=(" + py(str(config["username"])) + ", " + step.parameter("password", str(config["password"])) + ")")
    elif auth == api_input.KEY_HEADER:
        lines.append("headers[" + py(step.require("key_name")) + "] = " + step.parameter("key", str(config["key_value"])))
    elif auth == api_input.KEY_QUERY:
        lines.append("params.append([" + py(step.require("key_name")) + ", " + step.parameter("key", str(config["key_value"])) + "])")
    elif auth == api_input.OAUTH and "authorization" not in named:
        form = {"grant_type": "client_credentials", "client_id": str(config["client_id"])}
        if str(config["scope"]).strip():
            form["scope"] = str(config["scope"]).strip()
        token_url = step.parameter("token_url", step.require("token_url"))
        secret = step.parameter("client_secret", str(config["client_secret"]))
        lines.append("form = {**" + py(form) + ', "client_secret": ' + secret + "}")
        lines.append("token = session.post(" + token_url + ", data=form, timeout=" + timeout + ").json()")
        lines.append('headers["Authorization"] = "Bearer " + token["access_token"]')
    if style == api_input.PAGE_NUMBER:
        lines.append("params.append([" + py(name) + ", " + str(int(config["page_start"])) + "])")
    elif style == api_input.OFFSET:
        lines.append("params.append([" + py(name) + ", 0])")
    lines.append("url = " + step.parameter("url", url))
    lines.append("records = []")
    send = "session.request(" + py(method_name) + ", url, " + ", ".join(options) + ")"
    found = "page = response.json()" + dug(str(config["path"]).strip())
    if pages == 1:
        lines += ["response = " + send, "response.raise_for_status()", found, "records.extend(page if isinstance(page, list) else [page])"]
    else:
        nexts = [part for part in str(config["next_path"]).strip().split(".") if part.strip()]
        lookup = "document" + "".join(".get(" + py(part) + ", {})" for part in nexts[:-1]) + (".get(" + py(nexts[-1]) + ")" if nexts else "")
        loop = [
            "response = " + send,
            "response.raise_for_status()",
            "document = response.json()",
            found.replace("response.json()", "document", 1),
            "page = page if isinstance(page, list) else [page]",
            "records.extend(page)",
        ]
        match style:
            case api_input.NEXT_URL:
                step.need("from urllib.parse import urljoin")
                loop += ["link = " + lookup, "if not link:", STEP + "break", "url = urljoin(url, link)"]
            case api_input.LINK_HEADER:
                step.need("from urllib.parse import urljoin")
                loop += ['link = response.links.get("next", {}).get("url")', "if not link:", STEP + "break", "url = urljoin(url, link)"]
            case api_input.CURSOR:
                loop += ["cursor = " + lookup, 'if cursor in (None, False, ""):', STEP + "break"]
                loop.append("params = [pair for pair in params if pair[0] != " + py(name) + "] + [[" + py(name) + ", cursor]]")
            case api_input.PAGE_NUMBER:
                loop += ["if not page:", STEP + "break", "params[-1] = [" + py(name) + ", params[-1][1] + 1]"]
            case api_input.OFFSET:
                loop += ["if not page:", STEP + "break", "params[-1] = [" + py(name) + ", len(records)]"]
        if pause:
            step.need("import time")
            loop.append("time.sleep(" + str(pause / 1000) + ")")
        lines.append("for _ in range(" + str(pages) + "):")
        lines += [STEP + line for line in loop]
    lines.append("return records")
    fetch = step.function("fetch")
    block(step, function(fetch, "", lines))
    step.set("out", records_frame(fetch + "()", step.out_schema("out")))


def write_file(step: Step) -> None:
    config = step.config
    text = step.require("path")
    kind = formats.detect(PurePath(text), str(config["format"]))
    exists = str(config["exists"])
    if exists == output_data.APPEND and kind not in output_data.APPENDABLE:
        raise EngineError("append_unsupported", format=kind)
    schema = step.schema("in")
    split = str(config["split_by"]).strip()
    if split and split not in schema:
        raise EngineError("missing_column", column=split)
    exact_csv = kind == formats.CSV and (
        str(config["line_ending"]) == "crlf"
        or str(config["encoding"]) == output_data.UTF8_BOM
        or str(config["quote_style"]) == "non_numeric"
        or bool(str(config["time_format"]))
    )
    grouped_parquet = kind == formats.PARQUET and int(config["row_group_size"]) > 0
    if kind in SPARK_WRITES and not exact_csv and not grouped_parquet:
        spark_write(step, schema, text, kind, exists, split)
    else:
        pandas_write(step, schema, text, kind, exists, split)


def decimals_of(schema: pl.Schema, decimals: int, decimal_comma: bool) -> list[tuple[str, Doc]]:
    found: list[tuple[str, Doc]] = []
    for name, dtype in schema.items():
        if not dtype.is_float() or (decimals < 0 and not decimal_comma):
            continue
        value = f("format_string", py("%." + str(decimals) + "f"), col(name)) if decimals >= 0 else col(name).cast("string")
        if decimal_comma:
            value = f("regexp_replace", value, py("\\."), py(","))
        found.append((name, value.doc))
    return found


def spark_write(step: Step, schema: pl.Schema, text: str, kind: str, exists: str, split: str) -> None:
    config = step.config
    target = step.path("path", text)
    ops: list[Doc] = []
    options: dict[str, str] = {}
    if kind == formats.CSV:
        mark = output_data.separator(config, PurePath(text))
        decimal_comma = bool(config["decimal_comma"])
        if decimal_comma and mark == ",":
            raise EngineError("decimal_comma_delimiter")
        formatted = decimals_of(schema, int(config["decimals"]), decimal_comma)
        if formatted:
            ops.append(with_columns(formatted))
        options["header"] = py(bool(config["header"]))
        if mark != ",":
            options["sep"] = py(mark)
        style = str(config["quote_style"])
        if style == "always":
            options["quoteAll"] = "True"
        if style == "never":
            options["quote"] = py("")
        else:
            options["escape"] = py('"')
        if str(config["null_text"]):
            options["nullValue"] = py(str(config["null_text"]))
        if str(config["encoding"]) != output_data.UTF8:
            options["encoding"] = py(str(config["encoding"]))
        if str(config["date_format"]):
            options["dateFormat"] = py(java(str(config["date_format"])))
        if str(config["datetime_format"]):
            options["timestampFormat"] = py(java(str(config["datetime_format"])))
    appending = exists == output_data.APPEND
    if kind in (formats.CSV, formats.JSON_LINES) and str(config["text_compression"]) != "uncompressed" and not appending:
        options["compression"] = py(str(config["text_compression"]))
    if kind == formats.JSON_LINES:
        options["ignoreNullFields"] = "False"
    extra: list[Doc] = []
    if kind == formats.PARQUET:
        codec = str(config["compression"])
        options["compression"] = py(PARQUET_CODECS.get(codec, codec))
        level = int(config["compression_level"])
        if level and codec == "zstd":
            extra.append(join("**", py({"parquet.compression.codec.zstd.level": str(level)})))
    if exists != output_data.OVERWRITE:
        options = {"mode": py(MODES[exists]), **options}
    frame = chain(step.frame("in"), *ops) if ops else step.frame("in")
    kind_name = py(SPARK_WRITES[kind])
    named = [join(key + "=", value) for key, value in options.items()] + extra
    if split:
        step.helper(*FILE_PER_VALUE)
        step.code.line(call("write_file_per_value", frame, target, py(split), kind_name, *named))
    else:
        step.helper(*SINGLE_FILE)
        step.code.line(call("write_single_file", frame, target, kind_name, *named))


def pandas_write(step: Step, schema: pl.Schema, text: str, kind: str, exists: str, split: str) -> None:
    config = step.config
    step.need(PANDAS)
    step.need(OS)
    writer = step.function("write")
    lines: list[str] = []
    if kind == formats.CSV:
        lines += time_formats(config, schema)
    if split:
        step.need("import re")
        lines.append("stem, suffix = os.path.splitext(" + local(step.path("path", text)) + ")")
        lines.append("for value, part in table.groupby(" + py(split) + ", dropna=False):")
        lines.append(STEP + 'label = "(blank)" if pd.isna(value) or value == "" else re.sub(' + py(UNSAFE_NAME) + ', "_", str(value))')
        lines.append(STEP + 'target = stem + "_" + label + suffix')
        lines += [STEP + line for line in save_lines(step, schema, kind, exists, "part")]
    else:
        lines.append("target = " + local(step.path("path", text)))
        lines += save_lines(step, schema, kind, exists, "table")
    block(step, function(writer, "table", lines))
    step.code.line(call(writer, join(step.frame("in"), ".toPandas()")))


def time_formats(config: dict[str, object], schema: pl.Schema) -> list[str]:
    lines: list[str] = []
    for name, dtype in schema.items():
        if dtype == pl.Date and str(config["date_format"]):
            pattern = str(config["date_format"])
        elif isinstance(dtype, pl.Datetime) and str(config["datetime_format"]):
            pattern = str(config["datetime_format"])
        elif dtype == pl.Time and str(config["time_format"]):
            pattern = str(config["time_format"])
        else:
            continue
        parsed = "pd.to_datetime(table[" + py(name) + "]" + (', format="%H:%M:%S"' if dtype == pl.Time else "") + ")"
        lines.append("table[" + py(name) + "] = " + parsed + ".dt.strftime(" + py(pattern) + ")")
    return lines


def save_lines(step: Step, schema: pl.Schema, kind: str, exists: str, table: str) -> list[str]:
    config = step.config
    lines = ["os.makedirs(os.path.dirname(target), exist_ok=True)"]
    if exists == output_data.FAIL:
        lines += ["if os.path.exists(target):", STEP + "raise FileExistsError(target)"]
    appending = exists == output_data.APPEND
    match kind:
        case formats.CSV:
            mark = output_data.separator(config, PurePath(str(config["path"])))
            if bool(config["decimal_comma"]) and mark == ",":
                raise EngineError("decimal_comma_delimiter")
            header = py(bool(config["header"])) + (" and not os.path.exists(target)" if appending else "")
            options = ["sep=" + py(mark), "index=False", "header=" + header]
            if appending:
                options.append('mode="a"')
            if str(config["quote_style"]) != "necessary":
                options.append("quoting=" + PANDAS_QUOTING[str(config["quote_style"])])
            encoding = str(config["encoding"])
            if encoding != output_data.UTF8:
                options.append("encoding=" + py("utf-8-sig" if encoding == output_data.UTF8_BOM else encoding))
            if str(config["line_ending"]) == "crlf":
                options.append('lineterminator="\\r\\n"')
            if str(config["null_text"]):
                options.append("na_rep=" + py(str(config["null_text"])))
            if int(config["decimals"]) >= 0:
                options.append("float_format=" + py("%." + str(int(config["decimals"])) + "f"))
            if bool(config["decimal_comma"]):
                options.append('decimal=","')
            if str(config["text_compression"]) != "uncompressed":
                options.append("compression=" + py(str(config["text_compression"])))
            lines.append(table + ".to_csv(target, " + ", ".join(options) + ")")
        case formats.EXCEL:
            lines += excel_lines(step, schema, table)
        case formats.JSON:
            indent = ", indent=2" if bool(config["pretty"]) else ""
            lines.append(table + '.to_json(target, orient="records", date_format="iso", force_ascii=False' + indent + ")")
        case formats.JSON_LINES:
            mode = ', mode="a"' if appending else ""
            lines.append(table + '.to_json(target, orient="records", lines=True, date_format="iso", force_ascii=False' + mode + ")")
        case formats.PARQUET:
            codec = str(config["compression"])
            options = ["index=False", "compression=" + py(None if codec == "uncompressed" else codec)]
            if int(config["row_group_size"]):
                options.append("row_group_size=" + str(int(config["row_group_size"])))
            lines.append(table + ".to_parquet(target, " + ", ".join(options) + ")")
        case formats.ARROW:
            lines.append(table + ".to_feather(target, compression=" + py(str(config["arrow_compression"])) + ")")
        case other:
            raise EngineError("unknown_format", path=str(config["path"]), format=other)
    return lines


def excel_lines(step: Step, schema: pl.Schema, table: str) -> list[str]:
    config = step.config
    header = bool(config["header"])
    sheet = str(config["sheet"]).strip() or "Sheet1"
    style = TABLE_STYLES.get(str(config["table_style"]), "") if header else ""
    decimals = int(config["decimals"])
    options = ["sheet_name=" + py(sheet), "index=False", "header=" + py(header)]
    if bool(config["freeze_header"]) and header:
        options.append("freeze_panes=(1, 0)")
    lines = ['with pd.ExcelWriter(target, engine="openpyxl") as writer:', STEP + table + ".to_excel(writer, " + ", ".join(options) + ")"]
    extras: list[str] = []
    if style:
        step.need("from openpyxl.worksheet.table import Table, TableStyleInfo")
        info = "TableStyleInfo(name=" + py(style) + ", showRowStripes=True)"
        extras.append('sheet.add_table(Table(displayName="Table1", ref=sheet.dimensions, tableStyleInfo=' + info + "))")
    elif bool(config["filter_buttons"]) and header:
        extras.append("sheet.auto_filter.ref = sheet.dimensions")
    floats = [index + 1 for index, dtype in enumerate(schema.dtypes()) if dtype.is_float()]
    if decimals >= 0 and floats:
        extras.append("for column in sheet.iter_cols(min_row=" + ("2" if header else "1") + "):")
        extras.append(STEP + "if column[0].column in " + py(floats) + ":")
        extras.append(STEP * 2 + "for cell in column:")
        extras.append(STEP * 3 + "cell.number_format = " + py("0." + "0" * decimals if decimals else "0"))
    if bool(config["autofit"]):
        extras.append("for column in sheet.columns:")
        extras.append(STEP + 'width = max(len(str(cell.value or "")) for cell in column) + 2')
        extras.append(STEP + "sheet.column_dimensions[column[0].column_letter].width = width")
    if extras:
        lines.append(STEP + "sheet = writer.sheets[" + py(sheet) + "]")
        lines += [STEP + line for line in extras]
    return lines


IO_EMITTERS = {"input": read_file, "text_input": enter_data, "api_input": web_api, "output": write_file}
