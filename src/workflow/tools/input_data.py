# docs/tools/input_data.md
import glob
import io
import json
import re
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import polars as pl
import requests

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, State, Tool
from workflow.tools import csv_options, formats
from workflow.tools.records import MISSING, dig, records_of, to_frame

GLOB_CHARACTERS: frozenset[str] = frozenset("*?[")
IGNORED_PREFIXES: tuple[str, ...] = ("~$", ".")
DOWNLOAD_TIMEOUT = 60
RANGE = re.compile(r"^\s*[A-Za-z]{1,3}(\s*:\s*[A-Za-z]{1,3})?(\s*,\s*[A-Za-z]{1,3}(\s*:\s*[A-Za-z]{1,3})?)*\s*$")
CSV_WHEN = ("format", formats.CSV)
EXCEL_WHEN = ("format", formats.EXCEL)
TABLE_FORMATS = (formats.CSV, formats.EXCEL)
TYPED_FORMATS = (formats.CSV, formats.EXCEL, formats.JSON_LINES)
SOURCE = "source"
ONE = "one"
MANY = "many"


@dataclass(frozen=True, slots=True)
class Located:
    files: tuple[Path, ...]
    url: str
    format: str
    many: bool


def retarget(setting: Setting) -> Setting:
    if setting.key == "infer_length":
        return replace(setting, visible_when=("format", TYPED_FORMATS))
    if setting.key in ("detect_types", "header", "skip_rows"):
        return replace(setting, visible_when=("format", TABLE_FORMATS))
    return setting


SETTINGS: tuple[Setting, ...] = (
    Setting("path", "File, folder or web address (wildcards such as * allowed)", Kind.FILE_OPEN, "", file_filter=formats.READ_FILTER),
    Setting("format", "Format", Kind.CHOICE, formats.AUTO, choices=formats.READ_FORMATS, labels=formats.FORMAT_LABELS),
    Setting("subfolders", "Include files in subfolders", Kind.BOOLEAN, False, visible_when=(SOURCE, MANY)),
    Setting("sheet", "Sheet (empty = first sheet)", Kind.TEXT, "", visible_when=EXCEL_WHEN, also_when=("all_sheets", False), suggest=True),
    Setting("all_sheets", "Read all sheets and stack them", Kind.BOOLEAN, False, visible_when=EXCEL_WHEN),
    Setting("sheet_column", "Sheet name column (empty = none)", Kind.TEXT, "Sheet", visible_when=EXCEL_WHEN, also_when=("all_sheets", True)),
    Setting("table", "Excel table (empty = the whole sheet)", Kind.TEXT, "", visible_when=EXCEL_WHEN, suggest=True),
    *(retarget(setting) for setting in csv_options.settings(CSV_WHEN, CSV_WHEN)),
    Setting("excel_columns", "Columns to read (for example A:F, empty = all)", Kind.TEXT, "", visible_when=EXCEL_WHEN),
    Setting("records_path", "Records path (empty = the whole file)", Kind.TEXT, "", visible_when=("format", formats.JSON)),
    Setting("hive", "Read key=value folder names as columns", Kind.BOOLEAN, False, visible_when=("format", formats.PARQUET)),
    Setting("max_rows", "Read only the first rows (0 = all)", Kind.INTEGER, 0, minimum=0),
    Setting("add_file_name", "Add a column with the file name", Kind.BOOLEAN, False),
    Setting("file_name_column", "File name column", Kind.TEXT, "File", visible_when=("add_file_name", True)),
)


def is_pattern(text: str) -> bool:
    return any(character in text for character in GLOB_CHARACTERS)


def usable(path: Path) -> bool:
    return path.is_file() and not path.name.startswith(IGNORED_PREFIXES)


def find_files(path: Path, text: str, subfolders: bool) -> tuple[list[Path], bool]:
    if path.is_dir():
        pattern = path / "**" / "*" if subfolders else path / "*"
        return sorted(Path(found) for found in glob.glob(str(pattern), recursive=True)), True
    if path.is_file() or not is_pattern(text):
        return [path], False
    pattern = path.parent / "**" / path.name if subfolders else path
    return sorted(Path(found) for found in glob.glob(str(pattern), recursive=True)), True


def locate(config: Config, context: Context, text: str) -> Located:
    chosen = str(config["format"])
    if formats.is_web(text):
        return Located((), text, formats.detect(PurePosixPath(urlsplit(text).path), chosen), False)
    path = context.resolve(text)
    found, many = find_files(path, text, bool(config["subfolders"]))
    if not many:
        if not path.is_file():
            raise EngineError("file_not_found", path=path)
        return Located((path,), "", formats.detect(path, chosen), False)
    files = [file for file in found if usable(file)]
    if chosen != formats.AUTO:
        if path.is_dir():
            files = [file for file in files if formats.format_of(file) == chosen]
        return nonempty(files, path, chosen)
    files = [file for file in files if formats.format_of(file) is not None]
    kinds = {formats.format_of(file) for file in files}
    if len(kinds) > 1:
        raise EngineError("mixed_formats", path=path)
    return nonempty(files, path, next(iter(kinds), formats.AUTO))


def nonempty(files: list[Path], path: Path, format: str) -> Located:
    if not files:
        raise EngineError("no_files", path=path)
    return Located(tuple(files), "", format, True)


def stamp(file: Path) -> tuple[str, int, int]:
    status = file.stat()
    return (str(file.resolve()), status.st_mtime_ns, status.st_size)


def download(url: str) -> bytes:
    try:
        response = requests.get(url, timeout=DOWNLOAD_TIMEOUT)
    except requests.RequestException as error:
        raise EngineError("network_error", url=url, text=str(error)) from error
    if response.status_code >= 400:
        raise EngineError("http_error", status=response.status_code, url=url, reason=response.reason or "")
    return response.content


def with_column(frame: pl.LazyFrame, name: str, value: str) -> pl.LazyFrame:
    return frame.select(pl.lit(value).alias(name), pl.exclude(name))


def read_json(source: Path | bytes, name: str, config: Config) -> pl.LazyFrame:
    records = str(config["records_path"]).strip()
    if not records:
        return pl.read_json(source, infer_schema_length=None).lazy()
    raw = source if isinstance(source, bytes) else source.read_bytes()
    try:
        document = json.loads(raw)
    except ValueError as error:
        raise EngineError("bad_json", field=name, text=str(error)) from error
    found = dig(document, records)
    if found is MISSING:
        raise EngineError("missing_records", path=name, records=records)
    return to_frame(records_of(found), name).lazy()


def excel_reader(source: Path | bytes) -> object:
    try:
        import fastexcel
    except ModuleNotFoundError as error:
        raise EngineError("format_needs_package", format="Excel", package="fastexcel") from error
    return fastexcel.read_excel(io.BytesIO(source) if isinstance(source, bytes) else source)


def excel_options(config: Config, whole_table: bool) -> dict[str, object]:
    header = bool(config["header"])
    skip = int(config["skip_rows"])
    columns = str(config["excel_columns"]).strip()
    if columns and not RANGE.match(columns):
        raise EngineError("bad_range", range=columns)
    options: dict[str, object] = {}
    if not whole_table:
        options = {"header_row": skip} if header else {"skip_rows": skip}
    if columns:
        options["use_columns"] = columns.replace(" ", "")
    length = int(config["infer_length"])
    return {
        "has_header": header or whole_table,
        "read_options": options,
        "infer_schema_length": (length if length > 0 else None) if bool(config["detect_types"]) else 0,
        "raise_if_empty": False,
    }


def read_excel(source: Path | bytes, name: str, config: Config) -> list[pl.LazyFrame]:
    reader = excel_reader(source)
    table = str(config["table"]).strip()
    options = excel_options(config, table != "")
    book = io.BytesIO(source) if isinstance(source, bytes) else source
    if table:
        if table not in reader.table_names():
            raise EngineError("missing_table", path=name, table=table)
        return [pl.read_excel(book, table_name=table, **options).lazy()]
    names = list(reader.sheet_names)
    sheet = str(config["sheet"]).strip()
    column = str(config["sheet_column"]).strip()
    if bool(config["all_sheets"]):
        wanted = names
    else:
        wanted = [sheet or names[0]]
        if wanted[0] not in names:
            raise EngineError("missing_sheet", path=name, sheet=wanted[0])
    frames: list[pl.LazyFrame] = []
    for each in wanted:
        if isinstance(book, io.BytesIO):
            book.seek(0)
        frame = pl.read_excel(book, sheet_name=each, **options)
        if frame.width == 0 and len(wanted) > 1:
            continue
        lazy = frame.lazy()
        frames.append(with_column(lazy, column, each) if bool(config["all_sheets"]) and column else lazy)
    return frames


def read_one(source: Path | bytes, name: str, kind: str, config: Config) -> list[pl.LazyFrame]:
    match kind:
        case formats.CSV:
            return [csv_options.scan(source, config)]
        case formats.PARQUET:
            return [pl.scan_parquet(source, hive_partitioning=True if bool(config["hive"]) else None)]
        case formats.JSON_LINES:
            length = int(config["infer_length"])
            return [pl.scan_ndjson(source, infer_schema_length=length if length > 0 else None)]
        case formats.JSON:
            return [read_json(source, name, config)]
        case formats.ARROW:
            return [pl.scan_ipc(source)]
        case formats.EXCEL:
            return read_excel(source, name, config)
        case other:
            raise EngineError("unknown_format", path=name, format=other)


def stack(frames: list[pl.LazyFrame]) -> pl.LazyFrame:
    if len(frames) == 1:
        return frames[0]
    return pl.concat(frames, how="diagonal_relaxed")


def sources(found: Located) -> list[tuple[Path | bytes, str]]:
    if found.url:
        return [(download(found.url), PurePosixPath(urlsplit(found.url).path).name or found.url)]
    return [(file, file.name) for file in found.files]


class InputData(Tool):
    key = "input"
    label = "Read File"
    category = "Input & Output"
    icon = "input.svg"
    summary = "Read CSV, Excel, Parquet, JSON, JSON Lines or Arrow files: one file, several by pattern, or a whole folder."
    outputs = (Port("out", "Output"),)
    dynamic = True
    settings = SETTINGS

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        found = locate(config, context, cls.require(config, "path"))
        label = str(config["file_name_column"]).strip()
        tagged = bool(config["add_file_name"]) and label != ""
        frames: list[pl.LazyFrame] = []
        for source, name in sources(found):
            for frame in read_one(source, name, found.format, config):
                frames.append(with_column(frame, label, name) if tagged else frame)
        combined = stack(frames)
        limit = int(config["max_rows"])
        return {"out": combined.head(limit) if limit > 0 else combined}

    @classmethod
    def fingerprint(cls, config: Config, context: Context) -> object:
        text = str(config["path"]).strip()
        if not text or formats.is_web(text):
            return None
        try:
            found = locate(config, context, text)
        except EngineError:
            return None
        return [stamp(file) for file in found.files]

    @classmethod
    def state(cls, config: Config, context: Context) -> State:
        text = str(config.get("path", "")).strip()
        if not text:
            return State()
        many = not formats.is_web(text) and (is_pattern(text) or context.resolve(text).is_dir())
        values: dict[str, object] = {SOURCE: MANY if many else ONE}
        choices: dict[str, list[str]] = {}
        try:
            found = locate(config, context, text)
        except Exception:
            suffix = formats.format_of(PurePosixPath(urlsplit(text).path) if formats.is_web(text) else Path(text))
            values["format"] = suffix or ""
            return State(values, choices)
        values["format"] = found.format
        if found.format == formats.EXCEL and found.files:
            try:
                reader = excel_reader(found.files[0])
                choices["sheet"] = list(reader.sheet_names)
                choices["table"] = list(reader.table_names())
            except Exception:
                return State(values, choices)
        return State(values, choices)
