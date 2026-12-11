# docs/engine/datatypes.md
import polars as pl

from workflow.engine.messages import EngineError

TYPES: dict[str, pl.DataType] = {
    "String": pl.String(),
    "Int64": pl.Int64(),
    "Int32": pl.Int32(),
    "Int16": pl.Int16(),
    "Int8": pl.Int8(),
    "UInt64": pl.UInt64(),
    "UInt32": pl.UInt32(),
    "UInt16": pl.UInt16(),
    "UInt8": pl.UInt8(),
    "Float64": pl.Float64(),
    "Float32": pl.Float32(),
    "Decimal": pl.Decimal(38, 9),
    "Boolean": pl.Boolean(),
    "Date": pl.Date(),
    "Datetime": pl.Datetime("us"),
    "Time": pl.Time(),
    "Duration": pl.Duration("us"),
    "Categorical": pl.Categorical(),
}

COMMON_TYPES: tuple[str, ...] = ("Float64", "Decimal", "Int64", "Datetime", "Date", "Time", "Duration", "String", "Boolean")
MORE_TYPES: tuple[str, ...] = tuple(name for name in TYPES if name not in COMMON_TYPES)
TYPE_CHOICES: tuple[str, ...] = ("", *COMMON_TYPES, *MORE_TYPES)
TYPE_LABELS: dict[str, str] = {
    "": "Keep as is",
    "Float64": "Decimal number",
    "Decimal": "Fixed decimal number",
    "Int64": "Whole number",
    "Datetime": "Date/Time",
    "Date": "Date",
    "Time": "Time",
    "Duration": "Duration",
    "String": "Text",
    "Boolean": "True/False",
    "Int32": "Whole number (32-bit)",
    "Int16": "Whole number (16-bit)",
    "Int8": "Whole number (8-bit)",
    "UInt64": "Positive whole number (64-bit)",
    "UInt32": "Positive whole number (32-bit)",
    "UInt16": "Positive whole number (16-bit)",
    "UInt8": "Positive whole number (8-bit)",
    "Float32": "Decimal number (32-bit)",
    "Categorical": "Category",
}


TEXT_PARSED: dict[pl.DataType, str] = {pl.Date: "Date", pl.Datetime: "Datetime", pl.Time: "Time", pl.Boolean: "Boolean"}


def is_nested(dtype: pl.DataType) -> bool:
    return dtype.base_type() in (pl.Struct, pl.List, pl.Array, pl.Object, pl.Binary)


def restore(text: pl.Expr, dtype: pl.DataType) -> pl.Expr:
    name = TEXT_PARSED.get(dtype.base_type())
    if name is None:
        return text.cast(dtype, strict=False)
    parsed = cast(text, name, pl.String)
    return parsed.cast(dtype, strict=False) if dtype.base_type() == pl.Datetime else parsed


def cast(expr: pl.Expr, name: str, source: pl.DataType) -> pl.Expr:
    if not name:
        return expr
    target = TYPES.get(name)
    if target is None:
        raise EngineError("unknown_type", type=name)
    if source == pl.String:
        match name:
            case "Date":
                return expr.str.to_date(strict=False)
            case "Datetime":
                return expr.str.to_datetime(time_unit="us", strict=False)
            case "Time":
                return expr.str.to_time(strict=False)
            case "Boolean":
                lowered = expr.str.strip_chars().str.to_lowercase()
                return pl.when(lowered.is_in(["true", "yes", "1"])).then(True).when(
                    lowered.is_in(["false", "no", "0"])
                ).then(False)
    return expr.cast(target, strict=False)
