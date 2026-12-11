# docs/tools/aggregates.md
from collections.abc import Callable

import polars as pl

from workflow.engine.messages import EngineError

GROUP_BY = "Group By"
CONCATENATE = "Concatenate"
PERCENTILE = "Percentile"
WEIGHTED_AVERAGE = "Weighted Average"
ALL_ROWS = "All Rows"
COUNT_ROWS = "Count Rows"
LIST = "List"
DISTINCT_LIST = "Distinct List"

DEFAULT_SEPARATOR = ", "
DEFAULT_PERCENT = 50.0
ESCAPES: tuple[tuple[str, str], ...] = (("\n", "\n"), ("\t", "\t"))


def lengths(column: pl.Expr) -> pl.Expr:
    return column.cast(pl.String).str.len_chars()


AGGREGATES: dict[str, Callable[[pl.Expr], pl.Expr]] = {
    "Sum": lambda c: c.sum(),
    "Average": lambda c: c.mean(),
    "Median": lambda c: c.median(),
    "Min": lambda c: c.min(),
    "Max": lambda c: c.max(),
    "Product": lambda c: c.product(),
    "Std Dev": lambda c: c.std(),
    "Variance": lambda c: c.var(),
    "Std Dev (Population)": lambda c: c.std(ddof=0),
    "Variance (Population)": lambda c: c.var(ddof=0),
    "Mode": lambda c: c.drop_nulls().mode().sort().first(),
    "Count": lambda c: c.count(),
    COUNT_ROWS: lambda c: c.len(),
    "Count Distinct": lambda c: c.n_unique(),
    "Count Null": lambda c: c.null_count(),
    "First": lambda c: c.first(),
    "Last": lambda c: c.last(),
    "First Non-Null": lambda c: c.drop_nulls().first(),
    "Last Non-Null": lambda c: c.drop_nulls().last(),
    "Longest": lambda c: c.cast(pl.String).sort_by(lengths(c)).last(),
    "Shortest": lambda c: c.cast(pl.String).sort_by(lengths(c), nulls_last=True).first(),
    CONCATENATE: lambda c: c.cast(pl.String).str.join(DEFAULT_SEPARATOR),
    LIST: lambda c: c.implode(),
    DISTINCT_LIST: lambda c: c.unique(maintain_order=True).implode(),
}

LIST_ACTIONS: frozenset[str] = frozenset({LIST, DISTINCT_LIST})
PIVOT_ACTIONS: tuple[str, ...] = tuple(name for name in AGGREGATES if name not in LIST_ACTIONS)
ROW_ACTIONS: frozenset[str] = frozenset({COUNT_ROWS, ALL_ROWS})
NUMBER_ACTIONS: frozenset[str] = frozenset(
    {
        "Sum",
        "Average",
        "Median",
        "Product",
        "Std Dev",
        "Variance",
        "Std Dev (Population)",
        "Variance (Population)",
        PERCENTILE,
        WEIGHTED_AVERAGE,
    }
)
SUMMARY_ACTIONS: tuple[str, ...] = (GROUP_BY, *AGGREGATES, PERCENTILE, WEIGHTED_AVERAGE, ALL_ROWS)


def is_number_like(dtype: pl.DataType) -> bool:
    if dtype.is_nested():
        return False
    return dtype not in (pl.String, pl.Binary, pl.Categorical, pl.Null, pl.Object) and not isinstance(dtype, pl.Enum)


def check_field(action: str, field: str, dtype: pl.DataType) -> None:
    if action in NUMBER_ACTIONS and not is_number_like(dtype):
        raise EngineError("not_number_field", field=field)


def separator(option: str) -> str:
    if option == "":
        return DEFAULT_SEPARATOR
    text = option
    for escaped, real in ESCAPES:
        text = text.replace(escaped, real)
    return text


def percent(option: str, field: str) -> float:
    text = option.strip().rstrip("%").strip()
    if text == "":
        return DEFAULT_PERCENT
    try:
        value = float(text)
    except ValueError as error:
        raise EngineError("bad_value", value=option, kind="percentage", field=field) from error
    if not 0 <= value <= 100:
        raise EngineError("bad_value", value=option, kind="percentage", field=field)
    return value


def measure(action: str, field: str, option: str) -> pl.Expr:
    if action == ALL_ROWS:
        return pl.struct(pl.all()).implode()
    if action == COUNT_ROWS:
        return pl.len()
    column = pl.col(field)
    if action == CONCATENATE:
        return column.cast(pl.String).str.join(separator(option))
    if action == PERCENTILE:
        return column.quantile(percent(option, field) / 100)
    if action == WEIGHTED_AVERAGE:
        weight = pl.col(option.strip())
        total = pl.when(column.is_not_null()).then(weight).sum()
        return pl.when(total != 0).then((column * weight).sum() / total)
    return AGGREGATES[action](column)


def default_name(action: str, field: str, option: str) -> str:
    stem = action.replace(" ", "")
    if action == PERCENTILE:
        stem += str(percent(option, field)).removesuffix(".0")
    return stem if action in ROW_ACTIONS else stem + "_" + field
