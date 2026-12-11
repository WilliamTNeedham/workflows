# docs/tools/record_id.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns
from workflow.tools.fields import ensure_new

NUMBER = "Number"
PADDED = "Text with leading zeros"
FIRST = "First"
LAST = "Last"
AFTER = "After a field"


class RecordId(Tool):
    key = "record_id"
    label = "Row Number"
    category = "Columns"
    icon = "record_id.svg"
    summary = "Add a running number to every row: choose the start, step, restart per group, zero padding and position."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("field", "Field name", Kind.TEXT, "RecordID"),
        Setting("start", "Start at", Kind.INTEGER, 1),
        Setting("step", "Step", Kind.INTEGER, 1),
        Setting("group_by", "Restart for each (optional)", Kind.COLUMNS, port="in"),
        Setting("format", "Format", Kind.CHOICE, NUMBER, choices=(NUMBER, PADDED)),
        Setting("width", "Digits", Kind.INTEGER, 4, minimum=1, visible_when=("format", PADDED)),
        Setting("prefix", "Text before the number", Kind.TEXT, "", visible_when=("format", PADDED)),
        Setting("position", "Position", Kind.CHOICE, FIRST, choices=(FIRST, LAST, AFTER)),
        Setting("after", "After field", Kind.COLUMN, "", port="in", visible_when=("position", AFTER)),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        name = cls.require(config, "field")
        ensure_new(schema, name)
        groups = [str(group) for group in config["group_by"]]
        require_columns(frame, groups)
        index = pl.int_range(pl.len(), dtype=pl.Int64)
        if groups:
            index = index.over(groups)
        counter = index * int(config["step"]) + int(config["start"])
        if config["format"] == PADDED:
            counter = pl.concat_str(pl.lit(str(config["prefix"])), counter.cast(pl.String).str.zfill(int(config["width"])))
        counter = counter.alias(name)
        names = schema.names()
        match config["position"]:
            case "Last":
                return {"out": frame.select(pl.all(), counter)}
            case "After a field":
                after = cls.require(config, "after")
                if after not in schema:
                    raise EngineError("missing_column", column=after)
                cut = names.index(after) + 1
                return {"out": frame.select(*(pl.col(n) for n in names[:cut]), counter, *(pl.col(n) for n in names[cut:]))}
        return {"out": frame.select(counter, pl.all())}
