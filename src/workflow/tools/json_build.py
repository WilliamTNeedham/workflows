# docs/tools/json_build.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool


class JsonBuild(Tool):
    key = "json_build"
    label = "Build JSON"
    category = "JSON"
    icon = "json_build.svg"
    summary = "Write chosen fields as one JSON object per row into a text field."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Fields (none ticked = every field)", Kind.COLUMNS, port="in"),
        Setting("output", "New field name", Kind.TEXT, "JSON"),
        Setting("drop", "Remove the fields that went into the JSON", Kind.BOOLEAN, False),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        fields = [str(name) for name in config["fields"]] or schema.names()
        for name in fields:
            if name not in schema:
                raise EngineError("missing_column", column=name)
        output = cls.require(config, "output")
        built = frame.with_columns(pl.struct(fields).struct.json_encode().alias(output))
        if config["drop"]:
            built = built.drop([name for name in fields if name != output])
        return {"out": built}
