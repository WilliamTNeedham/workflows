# docs/tools/union.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, column_names

BY_NAME = "By name"
BY_POSITION = "By position"
COMMON = "Only fields in every input"
WIDEN = "Widen to a common type"
TO_TEXT = "Convert to text"
STRICT = "Stop with an error"
LABEL = "Input "


class Union(Tool):
    key = "union"
    label = "Append Rows"
    category = "Combine"
    icon = "union.svg"
    summary = "Stack any number of inputs, lining fields up by name or by position."
    inputs = (Port("in", "Inputs", multiple=True),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("mode", "Line up fields", Kind.CHOICE, BY_NAME, choices=(BY_NAME, BY_POSITION, COMMON)),
        Setting("types", "Fields with different types", Kind.CHOICE, WIDEN, choices=(WIDEN, TO_TEXT, STRICT)),
        Setting("source", "Source field (optional)", Kind.TEXT, ""),
        Setting("labels", "Source labels, one per line (default Input 1, Input 2, ...)", Kind.MULTILINE, ""),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frames = inputs.many("in")
        mode = config["mode"]
        if mode == BY_POSITION:
            names = column_names(frames[0])
            frames = [frames[0], *(by_position(frame, names) for frame in frames[1:])]
        elif mode == COMMON:
            others = [set(column_names(frame)) for frame in frames[1:]]
            shared = [name for name in column_names(frames[0]) if all(name in names for names in others)]
            frames = [frame.select(shared) for frame in frames]
        frames = reconcile(frames, str(config["types"]))
        source = str(config["source"]).strip()
        if source:
            labels = [line.strip() for line in str(config["labels"]).splitlines()]
            frames = [with_source(frame, source, label(labels, index)) for index, frame in enumerate(frames)]
        return {"out": pl.concat(frames, how="diagonal_relaxed")}


def by_position(frame: pl.LazyFrame, names: list[str]) -> pl.LazyFrame:
    own = column_names(frame)
    return frame.rename(dict(zip(own, names)))


def label(labels: list[str], index: int) -> str:
    named = labels[index] if index < len(labels) else ""
    return named or LABEL + str(index + 1)


def with_source(frame: pl.LazyFrame, source: str, text: str) -> pl.LazyFrame:
    if source in column_names(frame):
        raise EngineError("duplicate_field", field=source)
    return frame.with_columns(pl.lit(text).alias(source))


def reconcile(frames: list[pl.LazyFrame], types: str) -> list[pl.LazyFrame]:
    if types == WIDEN:
        return frames
    schemas = [frame.collect_schema() for frame in frames]
    seen: dict[str, pl.DataType] = {}
    conflicts: list[str] = []
    for schema in schemas:
        for name, dtype in schema.items():
            if name not in seen:
                seen[name] = dtype
            elif seen[name] != dtype and name not in conflicts:
                if types == STRICT:
                    raise EngineError("append_type_mismatch", field=name, first=str(seen[name]), second=str(dtype))
                conflicts.append(name)
    if not conflicts:
        return frames
    for name in conflicts:
        if any(schema[name].is_nested() for schema in schemas if name in schema):
            raise EngineError("nested_field", field=name)
    return [
        frame.with_columns(pl.col(name).cast(pl.String) for name in conflicts if name in schema)
        for frame, schema in zip(frames, schemas)
    ]
