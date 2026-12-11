# docs/tools/formula.md
import polars as pl

from workflow.engine.datatypes import TYPE_CHOICES, TYPE_LABELS, cast
from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, column_names
from workflow.formula.compiler import compile_expression


class Formula(Tool):
    key = "formula"
    label = "Formula"
    category = "Columns"
    icon = "formula.svg"
    summary = "Create or update fields with expressions, one after another."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting(
            "formulas",
            "Formulas",
            Kind.TABLE,
            columns=(
                Setting("field", "Output field", Kind.COLUMN, "", port="in"),
                Setting("type", "Type", Kind.CHOICE, "", choices=TYPE_CHOICES, labels=TYPE_LABELS),
                Setting("expression", "Expression", Kind.EXPRESSION, "", port="in"),
            ),
        ),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        names = column_names(frame)
        rows = config["formulas"]
        if not rows:
            raise EngineError("missing_setting", setting="Formulas")
        for row in rows:
            field = str(row.get("field", "")).strip()
            if not field:
                raise EngineError("missing_setting", setting="Output field")
            frame = frame.with_columns(compile_expression(str(row.get("expression", "")), names).alias(field))
            kind = str(row.get("type", ""))
            if kind:
                frame = frame.with_columns(cast(pl.col(field), kind, frame.collect_schema()[field]))
            if field not in names:
                names.append(field)
        return {"out": frame}
