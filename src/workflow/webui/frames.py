# docs/webui/frames.md
import math
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import polars as pl

from workflow.engine.datatypes import TYPES
from workflow.tools.conditions import family
from workflow.webui.protocol import Payload

TYPE_KINDS: tuple[str, ...] = (
    "text",
    "category",
    "record",
    "list",
    "integer",
    "fixed",
    "decimal",
    "date",
    "datetime",
    "time",
    "duration",
    "bool",
    "other",
)
TEMPORAL_KINDS: dict[object, str] = {
    pl.Date: "date",
    pl.Datetime: "datetime",
    pl.Time: "time",
    pl.Duration: "duration",
    pl.Boolean: "bool",
}
JSON_STARTS: tuple[str, ...] = ("{", "[")
JSON_SCAN_ROWS = 1000
JSON_SAMPLE = 20
SAFE_INTEGER = 2**53 - 1
PAGE_LIMIT = 1000
NAN_TEXT = "NaN"
INFINITY_TEXT = "Infinity"
NEGATIVE_INFINITY_TEXT = "-Infinity"


def type_kind(dtype: pl.DataType) -> str:
    base = dtype.base_type()
    if base == pl.String or base == pl.Enum:
        return "text"
    if base == pl.Categorical:
        return "category"
    if base == pl.Struct:
        return "record"
    if base == pl.List or base == pl.Array:
        return "list"
    if dtype.is_integer():
        return "integer"
    if base == pl.Decimal:
        return "fixed"
    if dtype.is_numeric():
        return "decimal"
    return TEMPORAL_KINDS.get(base, "other")


def looks_like_json(series: pl.Series) -> bool:
    texts = series.head(JSON_SCAN_ROWS).drop_nulls().str.strip_chars().to_list()
    sample = [text for text in texts if text][:JSON_SAMPLE]
    return bool(sample) and all(text.startswith(JSON_STARTS) for text in sample)


def nested_kind(series: pl.Series) -> str | None:
    dtype = series.dtype
    if isinstance(dtype, pl.Struct):
        return "record"
    if isinstance(dtype, pl.List | pl.Array):
        return "list"
    if dtype == pl.String and looks_like_json(series):
        return "json"
    return None


def safe_float(value: float) -> object:
    if math.isnan(value):
        return NAN_TEXT
    if math.isinf(value):
        return INFINITY_TEXT if value > 0 else NEGATIVE_INFINITY_TEXT
    return value


def cell(value: object) -> object:
    match value:
        case None | str() | bool():
            return value
        case int():
            return value if abs(value) <= SAFE_INTEGER else str(value)
        case float():
            return safe_float(value)
        case Decimal():
            return str(value)
        case datetime() | date() | time():
            return value.isoformat()
        case timedelta():
            return str(value)
        case bytes():
            return value.hex()
        case dict():
            return {str(key): cell(item) for key, item in value.items()}
        case list() | tuple():
            return [cell(item) for item in value]
    return str(value)


def converter(series: pl.Series) -> Callable[[object], object]:
    if series.dtype == pl.String or series.dtype == pl.Boolean:
        return lambda value: value
    return cell


def group_of(dtype: pl.DataType) -> str:
    base = dtype.base_type()
    if base == pl.String:
        return "Text"
    if base == pl.Struct:
        return "Record"
    if base == pl.List or base == pl.Array:
        return "List"
    if base == pl.Date:
        return "Date"
    if base == pl.Datetime:
        return "Date/Time"
    if base == pl.Time:
        return "Time"
    if base == pl.Duration:
        return "Duration"
    if base == pl.Boolean:
        return "True/False"
    if dtype.is_numeric():
        return "Number"
    return ""


def type_name(dtype: pl.DataType) -> str:
    base = dtype.base_type()
    return next((name for name, known in TYPES.items() if known.base_type() == base), "")


def record_keys(dtype: pl.DataType) -> list[str]:
    return [field.name for field in dtype.fields] if isinstance(dtype, pl.Struct) else []


def column_json(series: pl.Series) -> Payload:
    dtype = series.dtype
    group = group_of(dtype)
    return {
        "name": series.name,
        "dtype": str(dtype),
        "kind": type_kind(dtype),
        "nested": nested_kind(series),
        "numeric": dtype.is_numeric(),
        "family": family(dtype).value,
        "type": type_name(dtype),
        "group": group,
        "text_tools": group not in ("Record", "List") and dtype.base_type() != pl.Binary,
        "keys": record_keys(dtype),
    }


def schema_json(schema: pl.Schema) -> list[Payload]:
    return [
        {"name": name, "dtype": str(dtype), "kind": type_kind(dtype), "family": family(dtype).value}
        for name, dtype in schema.items()
    ]


def frame_json(frame: pl.DataFrame, offset: int = 0, limit: int | None = None) -> Payload:
    page = frame.slice(offset, limit if limit is not None else frame.height)
    columns = page.get_columns()
    cells = [[convert(value) for value in series.to_list()] for series in columns for convert in (converter(series),)]
    return {
        "columns": [column_json(series) for series in frame.get_columns()],
        "rows": [list(row) for row in zip(*cells)] if cells else [],
        "height": frame.height,
        "offset": offset,
    }

