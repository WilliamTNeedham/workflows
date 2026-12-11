# docs/tools/unnest.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool

STOP = "Stop with an error"
FILL = "Fill with empty values"


def expand_once(
    frame: pl.LazyFrame, chosen: list[str], keys: list[str], prefix: bool, separator: str, fill: bool
) -> tuple[pl.LazyFrame, list[str]]:
    schema = frame.collect_schema()
    columns: list[pl.Expr] = []
    created: list[str] = []
    taken = {name for name in schema if name not in chosen}
    for name, dtype in schema.items():
        if name not in chosen:
            columns.append(pl.col(name))
            continue
        present = [inner.name for inner in dtype.fields]
        for key in keys or present:
            new = name + separator + key if prefix else key
            if new in taken:
                raise EngineError("duplicate_field", field=new)
            taken.add(new)
            created.append(new)
            if key in present:
                columns.append(pl.col(name).struct.field(key).alias(new))
            elif fill:
                columns.append(pl.lit(None).alias(new))
            else:
                raise EngineError("missing_key", field=name, key=key)
    return frame.select(columns), created


def expand_records(
    frame: pl.LazyFrame, chosen: list[str], keys: list[str], prefix: bool, separator: str, levels: int, fill: bool
) -> pl.LazyFrame:
    depth = 0
    targets = chosen
    while targets and (levels == 0 or depth < levels):
        frame, created = expand_once(frame, targets, keys if depth == 0 else [], prefix, separator, fill)
        schema = frame.collect_schema()
        targets = [name for name in created if isinstance(schema[name], pl.Struct)]
        depth += 1
    return frame


class Unnest(Tool):
    key = "unnest"
    label = "Expand Record"
    category = "JSON"
    icon = "unnest.svg"
    summary = "Expand record (struct) fields into one column per key."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Record fields (none ticked = every record field)", Kind.COLUMNS, port="in"),
        Setting("keys", "Keys to keep, one per line (empty = all)", Kind.MULTILINE, ""),
        Setting("prefix", "Prefix new columns with the field name", Kind.BOOLEAN, True),
        Setting("separator", "Separator", Kind.TEXT, "."),
        Setting("levels", "Levels to expand (0 = every level)", Kind.INTEGER, 1, minimum=0),
        Setting("missing", "A listed key a record does not have", Kind.CHOICE, STOP, choices=(STOP, FILL)),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        chosen = [str(name) for name in config["fields"]] or [n for n, t in schema.items() if isinstance(t, pl.Struct)]
        for name in chosen:
            if name not in schema:
                raise EngineError("missing_column", column=name)
            if not isinstance(schema[name], pl.Struct):
                raise EngineError("not_struct_field", field=name)
        if not chosen:
            return {"out": frame}
        keys = [line.strip() for line in str(config["keys"]).splitlines() if line.strip()]
        expanded = expand_records(
            frame,
            chosen,
            keys,
            bool(config["prefix"]),
            str(config["separator"]),
            int(config["levels"]),
            config["missing"] == FILL,
        )
        return {"out": expanded}
