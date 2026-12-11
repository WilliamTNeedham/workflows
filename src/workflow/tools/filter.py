# docs/tools/filter.md
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.formula.compiler import compile_expression
from workflow.tools.conditions import compile_conditions

CONDITIONS = "Conditions"
EXPRESSION = "Expression"


class Filter(Tool):
    key = "filter"
    label = "Filter Rows"
    category = "Rows"
    icon = "filter.svg"
    summary = "Keep the rows that meet your conditions; the rest leave by the False output."
    inputs = (Port("in", "Input"),)
    outputs = (Port("true", "True"), Port("false", "False"))
    settings = (
        Setting("mode", "Filter with", Kind.CHOICE, CONDITIONS, choices=(CONDITIONS, EXPRESSION)),
        Setting("conditions", "Keep rows where", Kind.CONDITIONS, port="in", visible_when=("mode", CONDITIONS)),
        Setting("expression", "Condition", Kind.EXPRESSION, "", port="in", visible_when=("mode", EXPRESSION)),
    )

    @classmethod
    def configure(cls, config: Config) -> Config:
        resolved = super().configure(config)
        if "mode" not in config and str(config.get("expression", "")).strip():
            resolved["mode"] = EXPRESSION
        return resolved

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        if config["mode"] == EXPRESSION:
            condition = compile_expression(cls.require(config, "expression"), schema.names()).fill_null(False)
        else:
            condition = compile_conditions(list(config["conditions"]), schema)
        return {"true": frame.filter(condition), "false": frame.filter(~condition)}
