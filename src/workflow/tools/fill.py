# docs/tools/fill.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.tools.conditions import family, parse

DOWN = "Down"
UP = "Up"
BOTH = "Down, then up"
VALUE = "With a value"
MEAN = "With the average"
MEDIAN = "With the median"
MODE = "With the most common value"
LOWEST = "With the lowest value"
HIGHEST = "With the highest value"
INTERPOLATE = "By interpolating between values"
DIRECTIONS: tuple[str, ...] = (DOWN, UP, BOTH, VALUE, MEAN, MEDIAN, MODE, LOWEST, HIGHEST, INTERPOLATE)
SPREADING: tuple[str, ...] = (DOWN, UP, BOTH)
NUMERIC: tuple[str, ...] = (MEAN, MEDIAN, INTERPOLATE)
STATISTICS: tuple[str, ...] = (MEAN, MEDIAN, MODE, LOWEST, HIGHEST)


def missing(name: str, dtype: pl.DataType, blanks: bool, nan: bool) -> pl.Expr:
    column = pl.col(name)
    if blanks and dtype == pl.String:
        return pl.when(column.str.strip_chars() == "").then(None).otherwise(column)
    if nan and dtype.is_float():
        return pl.when(column.is_nan()).then(None).otherwise(column)
    return column


def statistic(column: pl.Expr, direction: str) -> pl.Expr:
    match direction:
        case "With the average":
            return column.mean()
        case "With the median":
            return column.median()
        case "With the lowest value":
            return column.min()
        case "With the highest value":
            return column.max()
    return column.drop_nulls().mode().sort().first()


def whole(value: pl.Expr, dtype: pl.DataType) -> pl.Expr:
    return value.round(0).cast(dtype, strict=False) if dtype.is_integer() else value.cast(dtype, strict=False)


def suits(direction: str, dtype: pl.DataType) -> bool:
    if direction in NUMERIC:
        return dtype.is_numeric()
    if direction in STATISTICS:
        return family(dtype).value != "other"
    return True


class Fill(Tool):
    key = "fill"
    label = "Fill Missing"
    category = "Clean Up"
    icon = "fill.svg"
    summary = "Fill missing values from neighbouring rows, with a value, or with the average, median, most common, lowest or highest value."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Fields (none ticked = every field)", Kind.COLUMNS, port="in"),
        Setting("direction", "Fill", Kind.CHOICE, DOWN, choices=DIRECTIONS),
        Setting("value", "Value", Kind.TEXT, "", visible_when=("direction", VALUE)),
        Setting("limit", "Fill at most this many rows in a row (0 = no limit)", Kind.INTEGER, 0, minimum=0, visible_when=("direction", SPREADING)),
        Setting("group_by", "Restart for each (optional)", Kind.COLUMNS, port="in"),
        Setting("blanks", "Treat empty text as missing", Kind.BOOLEAN, True),
        Setting("nan", "Treat NaN as missing", Kind.BOOLEAN, False),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        groups = [str(name) for name in config["group_by"]]
        chosen = [str(name) for name in config["fields"]]
        fields = chosen or [n for n in schema.names() if n not in groups]
        for name in fields + groups:
            if name not in schema:
                raise EngineError("missing_column", column=name)
        direction = str(config["direction"])
        limit = int(config["limit"]) or None
        filled: list[pl.Expr] = []
        for name in fields:
            dtype = schema[name]
            if not suits(direction, dtype):
                if chosen:
                    raise EngineError("not_number_field" if direction in NUMERIC else "nested_field", field=name)
                continue
            column = missing(name, dtype, bool(config["blanks"]), bool(config["nan"]))
            if direction == VALUE:
                value = parse(str(config["value"]), dtype, family(dtype), name)
                column = column.fill_null(pl.lit(value, dtype=dtype))
            elif direction in SPREADING:
                if direction != UP:
                    column = column.forward_fill(limit)
                if direction != DOWN:
                    column = column.backward_fill(limit)
                if groups:
                    column = column.over(groups)
            elif direction == INTERPOLATE:
                column = whole(column.interpolate(), dtype)
                if groups:
                    column = column.over(groups)
            else:
                found = statistic(column, direction)
                if direction in (MEAN, MEDIAN):
                    found = whole(found, dtype)
                column = column.fill_null(found.over(groups) if groups else found)
            filled.append(column.alias(name))
        return {"out": frame.with_columns(filled)}
