# docs/tools/json_parse.md
import io
import re

import polars as pl

from workflow.engine.datatypes import TYPE_CHOICES, TYPE_LABELS, cast
from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.tools.unnest import expand_records

EXPAND = "Expand into columns"
NESTED = "Replace with the nested value"
EXTRACT = "Extract values by path"
STOP = "Stop with an error"
EMPTY = "Leave empty"
WRAP_START = '{"v":'
WRAP_END = "}"
REASON = "error: "
ROOT = "$"
PATH = re.compile(r"""\$(\.[^.\[\]'"\s]+|\[\d+\]|\['[^']+'\]|\["[^"]+"\])*""")


def cleaned(field: str, lenient: bool) -> pl.Expr:
    text = pl.col(field).str.strip_chars()
    present = pl.when(text == "").then(None).otherwise(text)
    if not lenient:
        return present
    return pl.when(present.str.json_path_match(ROOT).is_not_null()).then(present)


def infer(frame: pl.LazyFrame, text: pl.Expr, field: str, rows: int) -> pl.DataType | None:
    values = text.drop_nulls()
    if rows > 0:
        values = values.head(rows)
    wrapped = pl.concat_str([pl.lit(WRAP_START), values, pl.lit(WRAP_END)]).str.join("\n")
    joined = frame.select(wrapped).collect().item()
    if not joined:
        return None
    try:
        parsed = pl.read_ndjson(io.BytesIO(joined.encode("utf-8")), infer_schema_length=None)
    except Exception as error:
        lines = str(error).splitlines()
        reason = next((line[len(REASON):] for line in lines if line.startswith(REASON)), lines[0] if lines else "")
        raise EngineError("bad_json", field=field, text=reason) from error
    return parsed.schema["v"]


def json_path(path: str, field: str) -> str:
    text = path.strip()
    full = text if text.startswith(ROOT) else (ROOT + text if text.startswith("[") else ROOT + "." + text)
    if PATH.fullmatch(full) is None:
        raise EngineError("bad_value", value=path, kind="JSON path", field=field)
    return full


class JsonParse(Tool):
    key = "json_parse"
    label = "Parse JSON"
    category = "JSON"
    icon = "json_parse.svg"
    summary = "Turn a field of JSON text into columns, a nested record or list, or values picked by path."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("field", "JSON field", Kind.COLUMN, "", port="in"),
        Setting("mode", "Result", Kind.CHOICE, EXPAND, choices=(EXPAND, NESTED, EXTRACT)),
        Setting(
            "paths",
            "Values to extract",
            Kind.TABLE,
            columns=(
                Setting("path", "Path (e.g. user.name or items[0].id)", Kind.TEXT, ""),
                Setting("name", "New field name", Kind.TEXT, ""),
                Setting("type", "Type", Kind.CHOICE, "", choices=TYPE_CHOICES, labels=TYPE_LABELS),
            ),
            visible_when=("mode", EXTRACT),
        ),
        Setting("drop_source", "Remove the JSON field afterwards", Kind.BOOLEAN, False, visible_when=("mode", EXTRACT)),
        Setting("prefix", "Prefix new columns with the field name", Kind.BOOLEAN, True, visible_when=("mode", EXPAND)),
        Setting("separator", "Separator", Kind.TEXT, ".", visible_when=("mode", EXPAND)),
        Setting("levels", "Levels of nested records to expand (0 = every level)", Kind.INTEGER, 1, minimum=0, visible_when=("mode", EXPAND)),
        Setting("output", "Store the result in a new field (blank = replace the JSON field)", Kind.TEXT, "", visible_when=("mode", (EXPAND, NESTED))),
        Setting("invalid", "Text that is not valid JSON", Kind.CHOICE, STOP, choices=(STOP, EMPTY)),
        Setting("rows", "Rows to read for the structure (0 = all)", Kind.INTEGER, 0, minimum=0, visible_when=("mode", (EXPAND, NESTED))),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        field = cls.require(config, "field")
        if field not in schema:
            raise EngineError("missing_column", column=field)
        if schema[field] != pl.String:
            raise EngineError("not_text_field", field=field)
        text = cleaned(field, config["invalid"] == EMPTY)
        if config["mode"] == EXTRACT:
            return {"out": cls.extract(config, frame, field, text)}
        dtype = infer(frame, text, field, int(config["rows"]))
        if dtype is None:
            return {"out": frame}
        target = str(config["output"]).strip() or field
        parsed = frame.with_columns(text.str.json_decode(dtype).alias(target))
        if config["mode"] == NESTED or not isinstance(dtype, pl.Struct):
            return {"out": parsed}
        return {
            "out": expand_records(
                parsed, [target], [], bool(config["prefix"]), str(config["separator"]), int(config["levels"]), False
            )
        }

    @classmethod
    def extract(cls, config: Config, frame: pl.LazyFrame, field: str, text: pl.Expr) -> pl.LazyFrame:
        rows = [row for row in config["paths"] if str(row.get("path", "")).strip()]
        if not rows:
            raise EngineError("missing_setting", setting="Values to extract")
        taken = set(frame.collect_schema().names())
        columns: list[pl.Expr] = []
        for row in rows:
            path = json_path(str(row["path"]), field)
            name = str(row.get("name", "")).strip() or path.removeprefix(ROOT + ".").removeprefix(ROOT)
            if name in taken:
                raise EngineError("duplicate_field", field=name)
            taken.add(name)
            columns.append(cast(text.str.json_path_match(path), str(row.get("type", "")), pl.String).alias(name))
        extracted = frame.with_columns(columns)
        return extracted.drop(field) if config["drop_source"] else extracted
