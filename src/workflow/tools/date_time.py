# docs/tools/date_time.md
from datetime import datetime

import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.tools.date_formats import (
    AUTO,
    CUSTOM,
    DATE_WRITE,
    EPOCH_DAYS,
    ORDERS,
    STYLES,
    read_date,
    read_datetime,
    read_time,
    to_strftime,
)

TO_DATE = "Text to date/time"
TO_TEXT = "Date/time to text"
FROM_NUMBER = "Number to date/time"
TO_NUMBER = "Date/time to number"
RETYPE = "Change date/time type"
ZONE = "Change time zone"
DIRECTIONS: tuple[str, ...] = (TO_DATE, TO_TEXT, FROM_NUMBER, TO_NUMBER, RETYPE, ZONE)
TARGETS: tuple[str, ...] = ("Date", "Datetime", "Time")
EXCEL = "Excel serial number"
UNIX_SECONDS = "Unix seconds"
UNIX_MILLISECONDS = "Unix milliseconds"
EPOCHS: tuple[str, ...] = (EXCEL, UNIX_SECONDS, UNIX_MILLISECONDS)
ORIGINS: dict[str, tuple[datetime, int]] = {
    EXCEL: (datetime.fromisoformat(EPOCH_DAYS), 86_400_000_000),
    UNIX_SECONDS: (datetime(1970, 1, 1), 1_000_000),
    UNIX_MILLISECONDS: (datetime(1970, 1, 1), 1_000),
}
MICROSECONDS = pl.Datetime("us")


def default_format(dtype: pl.DataType) -> str:
    if dtype == pl.Date:
        return "%Y-%m-%d"
    if dtype == pl.Time:
        return "%H:%M:%S"
    return "%Y-%m-%d %H:%M:%S"


def pattern_for(config: Config, dtype: pl.DataType | None) -> str | None:
    style = str(config["style"])
    typed = str(config["format"]).strip()
    if style == CUSTOM:
        return to_strftime(typed, dtype is not None) if typed else None
    if dtype is None or style == AUTO or dtype == pl.Time:
        return None
    return DATE_WRITE[style]


def to_temporal(text: pl.Expr, config: Config) -> pl.Expr:
    target = str(config["target"])
    pattern = pattern_for(config, None)
    if pattern is not None:
        match target:
            case "Datetime":
                return text.str.to_datetime(pattern, time_unit="us", strict=False)
            case "Time":
                return text.str.to_time(pattern, strict=False)
        return text.str.to_date(pattern, strict=False)
    style = str(config["style"])
    order = style if style in ORDERS else "Long"
    if style == CUSTOM:
        order = AUTO
    match target:
        case "Datetime":
            return read_datetime(text, order)
        case "Time":
            return read_time(text) if order != AUTO else text.str.to_time(strict=False)
    return read_date(text, order)


def from_number(column: pl.Expr, config: Config) -> pl.Expr:
    origin, factor = ORIGINS[str(config["epoch"])]
    moment = pl.lit(origin) + pl.duration(microseconds=(column.cast(pl.Float64, strict=False) * factor).round(0).cast(pl.Int64))
    match config["target"]:
        case "Date":
            return moment.dt.date()
        case "Time":
            return moment.dt.time()
    return moment.cast(MICROSECONDS)


def to_number(column: pl.Expr, dtype: pl.DataType, config: Config) -> pl.Expr:
    origin, factor = ORIGINS[str(config["epoch"])]
    moment = column.cast(MICROSECONDS)
    if dtype.base_type() == pl.Datetime and dtype.time_zone is not None:
        moment = column.dt.replace_time_zone(None)
    elapsed = (moment - pl.lit(origin)).dt.total_microseconds()
    if config["epoch"] == EXCEL:
        return elapsed / factor
    return elapsed // factor


def retyped(column: pl.Expr, dtype: pl.DataType, target: str) -> pl.Expr:
    match target:
        case "Date":
            return column.cast(pl.Date)
        case "Time":
            return column.dt.time() if dtype != pl.Date else column.cast(MICROSECONDS).dt.time()
    return column.cast(MICROSECONDS)


def check_zone(name: str) -> None:
    try:
        pl.select(pl.lit(datetime(2000, 1, 1)).dt.replace_time_zone(name))
    except Exception as error:
        raise EngineError("bad_value", value=name, kind="time zone name", field="Time zone") from error


def zoned(column: pl.Expr, dtype: pl.DataType, config: Config) -> pl.Expr:
    origin = str(config["zone"]).strip()
    target = str(config["to_zone"]).strip()
    for name in (origin, target):
        if name:
            check_zone(name)
    has_zone = dtype.time_zone is not None
    if not has_zone and (origin or target):
        column = column.dt.replace_time_zone(origin or "UTC")
    if target:
        column = column.dt.convert_time_zone(target)
    if config["drop_zone"]:
        column = column.dt.replace_time_zone(None)
    return column


class DateTime(Tool):
    key = "date_time"
    label = "Convert Dates"
    category = "Clean Up"
    icon = "date_time.svg"
    summary = "Read dates from text or numbers, write them as text or numbers, change their type, or change their time zone."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("field", "Field", Kind.COLUMN, "", port="in"),
        Setting("direction", "Convert", Kind.CHOICE, TO_DATE, choices=DIRECTIONS),
        Setting("target", "Read as", Kind.CHOICE, "Date", choices=TARGETS, visible_when=("direction", (TO_DATE, FROM_NUMBER, RETYPE))),
        Setting("style", "Date style", Kind.CHOICE, AUTO, choices=STYLES, visible_when=("direction", (TO_DATE, TO_TEXT))),
        Setting("format", "Custom format (e.g. dd/MM/yyyy HH:mm, or %d/%m/%Y %H:%M)", Kind.TEXT, "", visible_when=("style", CUSTOM)),
        Setting("epoch", "Number counts", Kind.CHOICE, EXCEL, choices=EPOCHS, visible_when=("direction", (FROM_NUMBER, TO_NUMBER))),
        Setting("zone", "Time zone of the values (e.g. Europe/London; empty = UTC)", Kind.TEXT, "", visible_when=("direction", (ZONE,))),
        Setting("to_zone", "Convert to time zone (empty = keep)", Kind.TEXT, "", visible_when=("direction", (ZONE,))),
        Setting("drop_zone", "Remove the time zone afterwards", Kind.BOOLEAN, False, visible_when=("direction", (ZONE,))),
        Setting("output", "New field name (empty = replace the field)", Kind.TEXT, ""),
    )

    @classmethod
    def configure(cls, config: Config) -> Config:
        resolved = super().configure(config)
        if "style" not in config and str(config.get("format", "")).strip():
            resolved["style"] = CUSTOM
        return resolved

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        field = cls.require(config, "field")
        if field not in schema:
            raise EngineError("missing_column", column=field)
        dtype = schema[field]
        column = pl.col(field)
        match config["direction"]:
            case "Date/time to text":
                if not dtype.is_temporal():
                    raise EngineError("not_date_field", field=field)
                converted = column.dt.to_string(pattern_for(config, dtype) or default_format(dtype))
            case "Number to date/time":
                if not (dtype.is_numeric() or dtype == pl.String):
                    raise EngineError("not_number_field", field=field)
                converted = from_number(column, config)
            case "Date/time to number":
                if not dtype.is_temporal() or dtype == pl.Time:
                    raise EngineError("not_date_field", field=field)
                converted = to_number(column, dtype, config)
            case "Change date/time type":
                if not dtype.is_temporal() or dtype == pl.Duration:
                    raise EngineError("not_date_field", field=field)
                converted = retyped(column, dtype, str(config["target"]))
            case "Change time zone":
                if dtype.base_type() != pl.Datetime:
                    raise EngineError("not_date_field", field=field)
                converted = zoned(column, dtype, config)
            case _:
                if dtype != pl.String:
                    raise EngineError("not_text_field", field=field)
                converted = to_temporal(column.str.strip_chars(), config)
        output = str(config["output"]).strip() or field
        return {"out": frame.with_columns(converted.alias(output))}
