# docs/tools/transpose.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, column_names, require_columns
from workflow.tools.join_keys import target_type

AUTOMATIC = "Common type (text when they differ)"
TEXT = "Always text"


def unified(schema: pl.Schema, data: list[str], as_text: bool) -> pl.DataType:
    kinds = [schema[name] for name in data]
    first = kinds[0]
    if not as_text and all(kind == first for kind in kinds):
        return first
    if any(kind.is_nested() for kind in kinds):
        raise EngineError("nested_field", field=next(name for name in data if schema[name].is_nested()))
    if as_text:
        return pl.String()
    merged = first
    for kind in kinds[1:]:
        merged = target_type(merged, kind)
    return merged


class Transpose(Tool):
    key = "transpose"
    label = "Unpivot"
    category = "Group & Pivot"
    icon = "transpose.svg"
    summary = "Turn columns into Name/Value rows (long format)."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("keys", "Key fields (kept on every row)", Kind.COLUMNS, port="in"),
        Setting("data", "Data fields (empty means all others)", Kind.COLUMNS, port="in"),
        Setting("name_field", "Name field", Kind.TEXT, "Name"),
        Setting("value_field", "Value field", Kind.TEXT, "Value"),
        Setting("value_type", "Type of the value field", Kind.CHOICE, AUTOMATIC, choices=(AUTOMATIC, TEXT)),
        Setting("drop_nulls", "Skip rows with an empty value", Kind.BOOLEAN, False),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        keys = [str(name) for name in config["keys"]]
        data = [str(name) for name in config["data"]] or [name for name in column_names(frame) if name not in keys]
        require_columns(frame, [*keys, *data])
        name_field = cls.require(config, "name_field")
        value_field = cls.require(config, "value_field")
        if not data:
            raise EngineError("missing_setting", setting="Data fields")
        schema = frame.collect_schema()
        dtype = unified(schema, data, config["value_type"] == TEXT)
        long = frame.with_columns(pl.col(data).cast(dtype)).unpivot(
            index=keys, on=data, variable_name=name_field, value_name=value_field
        )
        if config["drop_nulls"]:
            long = long.filter(pl.col(value_field).is_not_null())
        return {"out": long}
