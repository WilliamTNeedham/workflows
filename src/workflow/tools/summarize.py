# docs/tools/summarize.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns
from workflow.tools.aggregates import (
    GROUP_BY,
    ROW_ACTIONS,
    SUMMARY_ACTIONS,
    WEIGHTED_AVERAGE,
    check_field,
    default_name,
    measure,
)

APPEARANCE = "Order of first appearance"
ASCENDING = "Ascending"
DESCENDING = "Descending"


class Summarize(Tool):
    key = "summarize"
    label = "Group By"
    category = "Group & Pivot"
    icon = "summarize.svg"
    summary = "Group rows and compute sums, counts, averages, lists and more."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting(
            "fields",
            "Actions",
            Kind.TABLE,
            columns=(
                Setting("field", "Field", Kind.COLUMN, "", port="in"),
                Setting("action", "Action", Kind.CHOICE, GROUP_BY, choices=SUMMARY_ACTIONS),
                Setting("name", "Output name", Kind.TEXT, ""),
                Setting("option", "Option", Kind.TEXT, ""),
            ),
        ),
        Setting("order", "Order of groups", Kind.CHOICE, APPEARANCE, choices=(APPEARANCE, ASCENDING, DESCENDING)),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        rows = [
            row
            for row in config["fields"]
            if str(row.get("field", "")).strip() or str(row.get("action", GROUP_BY)) in ROW_ACTIONS
        ]
        if not rows:
            raise EngineError("missing_setting", setting="Actions")
        keys: list[pl.Expr] = []
        key_names: list[str] = []
        measures: list[pl.Expr] = []
        taken: set[str] = set()
        for row in rows:
            field = str(row.get("field", "")).strip()
            action = str(row.get("action", GROUP_BY))
            option = str(row.get("option", ""))
            name = str(row.get("name", "")).strip()
            if field:
                require_columns(frame, [field])
                check_field(action, field, schema[field])
            if action == WEIGHTED_AVERAGE:
                require_columns(frame, [option.strip()])
                check_field(action, option.strip(), schema[option.strip()])
            output = name or (field if action == GROUP_BY else default_name(action, field, option))
            if output in taken:
                raise EngineError("duplicate_field", field=output)
            taken.add(output)
            if action == GROUP_BY:
                keys.append(pl.col(field).alias(output))
                key_names.append(output)
            else:
                measures.append(measure(action, field, option).alias(output))
        if not keys:
            return {"out": frame.select(measures)}
        grouped = frame.group_by(keys, maintain_order=True).agg(measures)
        if config["order"] == APPEARANCE:
            return {"out": grouped}
        return {"out": grouped.sort(key_names, descending=config["order"] == DESCENDING, nulls_last=True)}
