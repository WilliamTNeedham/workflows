# docs/tools/running_total.md
from collections.abc import Callable

import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool

SUM = "Sum"
COUNT = "Count"
AVERAGE = "Average"
MINIMUM = "Min"
MAXIMUM = "Max"
PRODUCT = "Product"
DOWN = "Top to bottom"
UP = "Bottom to top"
LEAVE = "Leave empty"
CARRY = "Repeat the previous value"
ANY_TYPE = frozenset({COUNT})
ORDERED = frozenset({COUNT, MINIMUM, MAXIMUM})

RUNNING: dict[str, Callable[[pl.Expr, bool], pl.Expr]] = {
    SUM: lambda c, r: c.cum_sum(reverse=r),
    COUNT: lambda c, r: c.cum_count(reverse=r),
    AVERAGE: lambda c, r: c.cum_sum(reverse=r) / c.cum_count(reverse=r),
    MINIMUM: lambda c, r: c.cum_min(reverse=r),
    MAXIMUM: lambda c, r: c.cum_max(reverse=r),
    PRODUCT: lambda c, r: c.cum_prod(reverse=r),
}


def allowed(function: str, dtype: pl.DataType) -> bool:
    if function in ANY_TYPE:
        return True
    if function in ORDERED:
        return dtype.is_numeric() or dtype.is_temporal()
    return dtype.is_numeric()


class RunningTotal(Tool):
    key = "running_total"
    label = "Running Total"
    category = "Group & Pivot"
    icon = "running_total.svg"
    summary = "Add a running sum, count, average, minimum, maximum or product, optionally restarting for each group."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Fields to total", Kind.COLUMNS, port="in"),
        Setting("function", "Calculation", Kind.CHOICE, SUM, choices=tuple(RUNNING)),
        Setting("group_by", "Restart for each (optional)", Kind.COLUMNS, port="in"),
        Setting("order_by", "Order rows by (optional)", Kind.COLUMN, "", port="in"),
        Setting("direction", "Direction", Kind.CHOICE, DOWN, choices=(DOWN, UP)),
        Setting("nulls", "Rows with a missing value", Kind.CHOICE, LEAVE, choices=(LEAVE, CARRY)),
        Setting("prefix", "New field name prefix", Kind.TEXT, "RunTot_"),
        Setting("suffix", "New field name suffix", Kind.TEXT, ""),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        fields = [str(name) for name in config["fields"]]
        groups = [str(name) for name in config["group_by"]]
        order = str(config["order_by"]).strip()
        function = str(config["function"])
        if not fields:
            raise EngineError("missing_setting", setting="Fields to total")
        for name in fields + groups + ([order] if order else []):
            if name not in schema:
                raise EngineError("missing_column", column=name)
        reverse = config["direction"] == UP
        carry = config["nulls"] == CARRY
        totals: list[pl.Expr] = []
        for name in fields:
            if not allowed(function, schema[name]):
                raise EngineError("not_number_field", field=name)
            column = pl.col(name)
            total = RUNNING[function](column, reverse)
            if carry:
                total = total.backward_fill() if reverse else total.forward_fill()
            else:
                total = pl.when(column.is_not_null()).then(total)
            if groups or order:
                total = total.over(groups or None, order_by=order or None)
            totals.append(total.alias(str(config["prefix"]) + name + str(config["suffix"])))
        return {"out": frame.with_columns(totals)}
