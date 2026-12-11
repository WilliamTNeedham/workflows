# docs/tools/text_input.md
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.tools import csv_options


class TextInput(Tool):
    key = "text_input"
    label = "Enter Data"
    category = "Input & Output"
    icon = "text_input.svg"
    summary = "Type or paste a small table (comma, tab or semicolon separated, for example copied from Excel)."
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("data", "Data (one row per line, first row = column names)", Kind.MULTILINE, "Name,Value\nA,1\nB,2"),
        *csv_options.settings(text_only=True),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        cls.require(config, "data")
        return {"out": csv_options.scan(str(config["data"]).encode("utf-8"), config)}
