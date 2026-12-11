# docs/tools/append_fields.md
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, column_names
from workflow.tools.join_keys import chosen, clash_renames

ALL_ROWS = "All rows (every combination)"
FIRST_ROW = "First row only"
DEFAULT_SUFFIX = "_source"


class AppendFields(Tool):
    key = "append_fields"
    label = "Cross Join"
    category = "Combine"
    icon = "append_fields.svg"
    summary = "Add the source's fields to every target row (every combination of rows)."
    inputs = (Port("target", "Target"), Port("source", "Source"))
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Source fields to add (none ticked = all)", Kind.COLUMNS, port="source"),
        Setting("rows", "Source rows to use", Kind.CHOICE, ALL_ROWS, choices=(ALL_ROWS, FIRST_ROW)),
        Setting("prefix", "Prefix for source fields whose name is taken", Kind.TEXT, ""),
        Setting("suffix", "Suffix for source fields whose name is taken", Kind.TEXT, DEFAULT_SUFFIX),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        target = inputs.one("target")
        source = inputs.one("source")
        names = chosen(config["fields"], column_names(source))
        prefix = str(config["prefix"])
        suffix = str(config["suffix"]) or ("" if prefix else DEFAULT_SUFFIX)
        renames = clash_renames(set(column_names(target)), names, prefix, suffix)
        side = source.select(names).rename(renames)
        if config["rows"] == FIRST_ROW:
            side = side.head(1)
        return {"out": target.join(side, how="cross")}
