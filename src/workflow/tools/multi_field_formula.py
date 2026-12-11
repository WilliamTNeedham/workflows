# docs/tools/multi_field_formula.md
import polars as pl

from workflow.engine.datatypes import TYPE_CHOICES, TYPE_LABELS, cast
from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.formula.compiler import compile_expression
from workflow.formula.lexer import field_reference

CURRENT = "_CurrentField_"
PLACEHOLDER = "[" + CURRENT + "]"
REPLACE = "Replace the fields"
ADD = "Add new fields"


class MultiFieldFormula(Tool):
    key = "multi_field_formula"
    label = "Formula for Each Column"
    category = "Columns"
    icon = "multi_field_formula.svg"
    summary = "Apply one expression to many fields; [_CurrentField_] stands for each field in turn."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Fields", Kind.COLUMNS, port="in"),
        Setting("expression", "Expression", Kind.EXPRESSION, "", port="in", extra_fields=(CURRENT,)),
        Setting("type", "Result type", Kind.CHOICE, "", choices=TYPE_CHOICES, labels=TYPE_LABELS),
        Setting("output", "Output", Kind.CHOICE, REPLACE, choices=(REPLACE, ADD)),
        Setting("prefix", "New field prefix", Kind.TEXT, "", visible_when=("output", ADD)),
        Setting("suffix", "New field suffix", Kind.TEXT, "_new", visible_when=("output", ADD)),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        names = schema.names()
        fields = [str(name) for name in config["fields"]]
        if not fields:
            raise EngineError("missing_setting", setting="Fields")
        source = cls.require(config, "expression")
        compile_expression(source, [*names, CURRENT])
        kind = str(config["type"])
        adding = config["output"] == ADD
        results: list[pl.Expr] = []
        targets: list[str] = []
        for name in fields:
            if name not in schema:
                raise EngineError("missing_column", column=name)
            expression = compile_expression(source.replace(PLACEHOLDER, field_reference(name)), names)
            target = str(config["prefix"]) + name + str(config["suffix"]) if adding else name
            results.append(expression.alias(target))
            targets.append(target)
        frame = frame.with_columns(results)
        if kind:
            typed = frame.collect_schema()
            frame = frame.with_columns([cast(pl.col(target), kind, typed[target]) for target in targets])
        return {"out": frame}
