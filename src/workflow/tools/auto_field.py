# docs/tools/auto_field.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.tools.date_formats import ORDERS, read_date, read_datetime, read_time

BOOLEANS: tuple[str, ...] = ("Boolean",)
NUMBERS: tuple[str, ...] = ("Int64", "Float64")
DATES: tuple[str, ...] = ("Date", "Datetime", "Time")
BOOLEAN_WORDS: tuple[str, ...] = ("true", "false", "yes", "no")
LEADING_ZERO = r"^-?0\d"
PLAIN = "Plain (1234.56)"
COMMA_THOUSANDS = "1,234.56"
DOT_THOUSANDS = "1.234,56"
SPACE_THOUSANDS = "1 234,56"
NUMBER_FORMATS: tuple[str, ...] = (PLAIN, COMMA_THOUSANDS, DOT_THOUSANDS, SPACE_THOUSANDS)
CURRENCY = r"[\p{Sc}]"
SPACES = r"[\s  ]"


def cleaned(name: str) -> pl.Expr:
    text = pl.col(name).str.strip_chars()
    return pl.when(text == "").then(None).otherwise(text)


def numeric(name: str, config: Config) -> pl.Expr:
    text = cleaned(name)
    if config["currency"]:
        text = text.str.replace_all(CURRENCY, "").str.strip_chars()
    match config["number_format"]:
        case "1,234.56":
            return text.str.replace_all(",", "")
        case "1.234,56":
            return text.str.replace_all(r"\.", "").str.replace_all(",", ".")
        case "1 234,56":
            return text.str.replace_all(SPACES, "").str.replace(",", ".")
    return text


def typed(value: pl.Expr, kind: str, order: str) -> pl.Expr:
    match kind:
        case "Boolean":
            lowered = value.str.to_lowercase()
            return pl.when(lowered.is_in(["true", "yes"])).then(True).when(lowered.is_in(["false", "no"])).then(False)
        case "Date":
            return read_date(value, order)
        case "Datetime":
            return read_datetime(value, order)
        case "Time":
            return read_time(value)
    return value.cast(pl.Int64 if kind == "Int64" else pl.Float64, strict=False)


def source(name: str, kind: str, config: Config) -> pl.Expr:
    return numeric(name, config) if kind in NUMBERS else cleaned(name)


def fits(name: str, kind: str, config: Config) -> pl.Expr:
    value = source(name, kind, config)
    if kind == "Boolean":
        failed = value.is_not_null() & ~value.str.to_lowercase().is_in(BOOLEAN_WORDS)
    else:
        failed = value.is_not_null() & typed(value, kind, str(config["date_order"])).is_null()
        if kind in NUMBERS and not config["leading_zeros"]:
            failed = failed | value.str.contains(LEADING_ZERO).fill_null(False)
    return (~failed.any()).alias(kind)


def candidates(config: Config) -> tuple[str, ...]:
    return (
        (BOOLEANS if config["booleans"] else ())
        + (NUMBERS if config["numbers"] else ())
        + (DATES if config["dates"] else ())
    )


class AutoField(Tool):
    key = "auto_field"
    label = "Detect Types"
    category = "Clean Up"
    icon = "auto_field.svg"
    summary = "Give text fields the type their values fit: true/false, whole number, decimal, date or time."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Fields to check (none ticked = every text field)", Kind.COLUMNS, port="in"),
        Setting("booleans", "Detect true/false", Kind.BOOLEAN, True),
        Setting("numbers", "Detect numbers", Kind.BOOLEAN, True),
        Setting("dates", "Detect dates and times", Kind.BOOLEAN, True),
        Setting("number_format", "Number format", Kind.CHOICE, PLAIN, choices=NUMBER_FORMATS),
        Setting("currency", "Ignore currency symbols in numbers", Kind.BOOLEAN, False),
        Setting("leading_zeros", "Treat numbers with leading zeros as numbers", Kind.BOOLEAN, False),
        Setting("date_order", "Date order", Kind.CHOICE, ORDERS[0], choices=ORDERS),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        chosen = [str(name) for name in config["fields"]] or [n for n, t in schema.items() if t == pl.String]
        for name in chosen:
            if name not in schema:
                raise EngineError("missing_column", column=name)
            if schema[name] != pl.String:
                raise EngineError("not_text_field", field=name)
        kinds = candidates(config)
        if not chosen or not kinds:
            return {"out": frame}
        checks = [
            pl.struct([cleaned(name).is_not_null().any().alias("filled"), *(fits(name, kind, config) for kind in kinds)]).alias(name)
            for name in chosen
        ]
        found = frame.select(checks).collect().row(0, named=True)
        order = str(config["date_order"])
        changes: list[pl.Expr] = []
        for name in chosen:
            verdict = found[name]
            if not verdict["filled"]:
                continue
            kind = next((kind for kind in kinds if verdict[kind]), None)
            if kind is not None:
                changes.append(typed(source(name, kind, config), kind, order).alias(name))
        return {"out": frame.with_columns(changes) if changes else frame}
