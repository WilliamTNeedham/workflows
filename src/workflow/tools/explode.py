# docs/tools/explode.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool


class Explode(Tool):
    key = "explode"
    label = "Expand List"
    category = "JSON"
    icon = "explode.svg"
    summary = "Give each item of a list field its own row, repeating the other fields."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "List fields", Kind.COLUMNS, port="in"),
        Setting("keep_empty", "Keep rows whose list is empty (as null)", Kind.BOOLEAN, True),
        Setting("position", "Position field name (optional)", Kind.TEXT, ""),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        fields = [str(name) for name in config["fields"]]
        if not fields:
            raise EngineError("missing_setting", setting="List fields")
        for name in fields:
            if name not in schema:
                raise EngineError("missing_column", column=name)
            if not isinstance(schema[name], pl.List | pl.Array):
                raise EngineError("not_list_field", field=name)
        keep_empty = bool(config["keep_empty"])
        position = str(config["position"]).strip()
        if position:
            length = pl.col(fields[0]).list.len()
            frame = frame.with_columns(pl.int_ranges(1, length + 1).alias(position))
            fields = [*fields, position]
        return {"out": frame.explode(fields, empty_as_null=keep_empty, keep_nulls=keep_empty)}
