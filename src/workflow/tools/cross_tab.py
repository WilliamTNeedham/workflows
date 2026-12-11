# docs/tools/cross_tab.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns
from workflow.tools.aggregates import CONCATENATE, DEFAULT_SEPARATOR, PIVOT_ACTIONS, check_field, measure

NULL_HEADER = "Null"
APPEARANCE = "Order of first appearance"
ASCENDING = "Ascending"
DESCENDING = "Descending"


class CrossTab(Tool):
    key = "cross_tab"
    label = "Pivot"
    category = "Group & Pivot"
    icon = "cross_tab.svg"
    summary = "Turn the values of one field into new columns (wide format)."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("group", "Group by", Kind.COLUMNS, port="in"),
        Setting("header", "New column headers from", Kind.COLUMN, "", port="in"),
        Setting("value", "Values from", Kind.COLUMN, "", port="in"),
        Setting("method", "Combine values with", Kind.CHOICE, "Sum", choices=PIVOT_ACTIONS),
        Setting("separator", "Separator", Kind.TEXT, DEFAULT_SEPARATOR, visible_when=("method", CONCATENATE)),
        Setting("order", "Order of new columns", Kind.CHOICE, APPEARANCE, choices=(APPEARANCE, ASCENDING, DESCENDING)),
        Setting("fill", "Fill empty cells with (blank = null)", Kind.TEXT, ""),
        Setting("prefix", "New column name prefix", Kind.TEXT, ""),
        Setting("null_header", "Name for empty headers", Kind.TEXT, NULL_HEADER),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        header = cls.require(config, "header")
        value = cls.require(config, "value")
        group = [str(name) for name in config["group"]]
        if not group:
            raise EngineError("missing_setting", setting="Group by")
        require_columns(frame, [*group, header, value])
        method = str(config["method"])
        check_field(method, value, frame.collect_schema()[value])
        empty = str(config["null_header"]) or NULL_HEADER
        prefix = str(config["prefix"])
        text = pl.col(header).cast(pl.String).fill_null(empty)
        distinct = frame.select(pl.col(header).unique(maintain_order=True)).collect()
        if config["order"] != APPEARANCE:
            distinct = distinct.sort(header, descending=config["order"] == DESCENDING, nulls_last=True)
        headers = list(dict.fromkeys(distinct.select(text).to_series().to_list()))
        for name in headers:
            if prefix + name in group:
                raise EngineError("duplicate_field", field=prefix + name)
        combined = (
            frame.group_by([*group, header], maintain_order=True)
            .agg(measure(method, value, str(config["separator"])).alias(value))
            .with_columns(text)
        )
        wide = combined.pivot(on=header, on_columns=headers, index=group, values=value, aggregate_function="first")
        fill = str(config["fill"])
        if fill != "" and headers:
            dtype = wide.collect_schema()[headers[0]]
            try:
                filler = pl.Series([fill]).cast(dtype)
            except Exception as error:
                raise EngineError("bad_value", value=fill, kind=str(dtype), field=value) from error
            wide = wide.with_columns(pl.col(headers).fill_null(pl.lit(filler[0], dtype=dtype)))
        if prefix:
            wide = wide.rename({name: prefix + name for name in headers})
        return {"out": wide}
