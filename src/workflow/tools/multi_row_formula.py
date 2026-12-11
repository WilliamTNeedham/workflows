# docs/tools/multi_row_formula.md
import polars as pl

from workflow.engine.datatypes import TYPE_CHOICES, TYPE_LABELS, cast
from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.formula.compiler import compile_expression
from workflow.formula.rows import row_resolver

NULLS = "Null"
ZEROS = "0 or empty text"


class MultiRowFormula(Tool):
    key = "multi_row_formula"
    label = "Formula Across Rows"
    category = "Columns"
    icon = "multi_row_formula.svg"
    summary = "Compute a field from other rows: [Row-1:Field] is the row above, [Row+1:Field] the row below."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("field", "Output field (new or existing)", Kind.COLUMN, "", port="in"),
        Setting("type", "Type", Kind.CHOICE, "", choices=TYPE_CHOICES, labels=TYPE_LABELS),
        Setting("expression", "Expression", Kind.EXPRESSION, "", port="in", row_references=True),
        Setting("group_by", "Restart for each (optional)", Kind.COLUMNS, port="in"),
        Setting("missing", "Rows that don't exist count as", Kind.CHOICE, NULLS, choices=(NULLS, ZEROS)),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        field = cls.require(config, "field")
        groups = [str(name) for name in config["group_by"]]
        for name in groups:
            if name not in schema:
                raise EngineError("missing_column", column=name)
        zeros = config["missing"] == ZEROS

        def default(name: str) -> object:
            if not zeros or name not in schema:
                return None
            if schema[name].is_numeric():
                return 0
            return "" if schema[name] == pl.String else None

        resolve = row_resolver(schema.names(), groups, default)
        expression = compile_expression(cls.require(config, "expression"), schema.names(), resolve)
        frame = frame.with_columns(expression.alias(field))
        kind = str(config["type"])
        if kind:
            frame = frame.with_columns(cast(pl.col(field), kind, frame.collect_schema()[field]))
        return {"out": frame}
