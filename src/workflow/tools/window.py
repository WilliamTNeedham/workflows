# docs/tools/window.md
from collections.abc import Callable

import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns
from workflow.tools.aggregates import is_number_like

TRAILING = "Current and previous rows"
CENTERED = "Rows around the current row"
LEADING = "Current and next rows"
COUNT = "Moving Count"
PREVIOUS = "Previous Value"
NEXT = "Next Value"
CHANGE = "Change from Previous"
PERCENT_CHANGE = "Percent Change from Previous"
GROUP_TOTAL = "Group Total"
GROUP_AVERAGE = "Group Average"
PERCENT_OF_TOTAL = "Percent of Group Total"
ASCENDING = "Ascending"
DESCENDING = "Descending"

Rolling = Callable[[pl.Expr, int, int, bool], pl.Expr]

MOVING: dict[str, Rolling] = {
    "Moving Average": lambda c, w, m, k: c.rolling_mean(w, min_samples=m, center=k),
    "Moving Sum": lambda c, w, m, k: c.rolling_sum(w, min_samples=m, center=k),
    "Moving Min": lambda c, w, m, k: c.rolling_min(w, min_samples=m, center=k),
    "Moving Max": lambda c, w, m, k: c.rolling_max(w, min_samples=m, center=k),
    "Moving Median": lambda c, w, m, k: c.rolling_median(w, min_samples=m, center=k),
    "Moving Std Dev": lambda c, w, m, k: c.rolling_std(w, min_samples=m, center=k),
    COUNT: lambda c, w, m, k: c.is_not_null().cast(pl.Int64).rolling_sum(w, min_samples=m, center=k),
}
NEIGHBOURS: tuple[str, ...] = (PREVIOUS, NEXT, CHANGE, PERCENT_CHANGE)
GROUPS: tuple[str, ...] = (GROUP_TOTAL, GROUP_AVERAGE, PERCENT_OF_TOTAL)
FUNCTIONS: tuple[str, ...] = (*MOVING, *NEIGHBOURS, *GROUPS)
ANY_TYPE = frozenset({COUNT, PREVIOUS, NEXT})
CHANGES = frozenset({CHANGE})
SHORT: dict[str, str] = {name: name.title().replace(" ", "") for name in FUNCTIONS}


def moving(function: str, column: pl.Expr, size: int, position: str, full: bool) -> pl.Expr:
    minimum = size if full else 1
    if position == LEADING:
        return MOVING[function](column.reverse(), size, minimum, False).reverse()
    return MOVING[function](column, size, minimum, position == CENTERED)


def neighbour(function: str, column: pl.Expr, offset: int) -> pl.Expr:
    before = column.shift(offset)
    if function == PREVIOUS:
        return before
    if function == NEXT:
        return column.shift(-offset)
    if function == CHANGE:
        return column - before
    return pl.when(before != 0).then((column / before - 1) * 100)


def group_statistic(function: str, column: pl.Expr) -> pl.Expr:
    if function == GROUP_TOTAL:
        return column.sum()
    if function == GROUP_AVERAGE:
        return column.mean()
    total = column.sum()
    return pl.when(total != 0).then(column / total * 100)


def allowed(function: str, dtype: pl.DataType) -> bool:
    if function in ANY_TYPE:
        return True
    if function in CHANGES:
        return dtype.is_numeric() or dtype.is_temporal()
    return is_number_like(dtype) and not dtype.is_temporal()


class Window(Tool):
    key = "window"
    label = "Window Calculations"
    category = "Group & Pivot"
    icon = "window.svg"
    summary = "Moving averages and sums, previous and next values, changes and shares of a group total."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Fields", Kind.COLUMNS, port="in"),
        Setting("function", "Calculation", Kind.CHOICE, "Moving Average", choices=FUNCTIONS),
        Setting("size", "Rows in the window", Kind.INTEGER, 3, minimum=1, visible_when=("function", tuple(MOVING))),
        Setting(
            "position",
            "Window covers",
            Kind.CHOICE,
            TRAILING,
            choices=(TRAILING, CENTERED, LEADING),
            visible_when=("function", tuple(MOVING)),
        ),
        Setting(
            "full",
            "Leave empty until the window is full",
            Kind.BOOLEAN,
            False,
            visible_when=("function", tuple(MOVING)),
        ),
        Setting("offset", "Rows back or ahead", Kind.INTEGER, 1, minimum=1, visible_when=("function", NEIGHBOURS)),
        Setting("group_by", "Calculate within each (optional)", Kind.COLUMNS, port="in"),
        Setting("order_by", "Order rows by (optional)", Kind.COLUMN, "", port="in"),
        Setting("direction", "Order", Kind.CHOICE, ASCENDING, choices=(ASCENDING, DESCENDING)),
        Setting("prefix", "New field name prefix", Kind.TEXT, ""),
        Setting("suffix", "New field name suffix (blank = the calculation's name)", Kind.TEXT, ""),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        fields = [str(name) for name in config["fields"]]
        groups = [str(name) for name in config["group_by"]]
        order = str(config["order_by"]).strip()
        function = str(config["function"])
        if not fields:
            raise EngineError("missing_setting", setting="Fields")
        require_columns(frame, [*fields, *groups, *([order] if order else [])])
        schema = frame.collect_schema()
        prefix = str(config["prefix"])
        suffix = str(config["suffix"]) or ("" if prefix else "_" + SHORT[function])
        results: list[pl.Expr] = []
        for name in fields:
            if not allowed(function, schema[name]):
                raise EngineError("not_number_field", field=name)
            column = pl.col(name)
            if function in MOVING:
                result = moving(function, column, int(config["size"]), str(config["position"]), bool(config["full"]))
            elif function in NEIGHBOURS:
                result = neighbour(function, column, int(config["offset"]))
            else:
                result = group_statistic(function, column)
            if function in GROUPS:
                result = result.over(groups) if groups else result
            elif groups or order:
                result = result.over(groups or None, order_by=order or None, descending=config["direction"] == DESCENDING)
            results.append(result.alias(prefix + name + suffix))
        return {"out": frame.with_columns(results)}
