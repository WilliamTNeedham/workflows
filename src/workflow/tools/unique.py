# docs/tools/unique.md
import polars as pl

from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, column_names, require_columns

FIRST = "First row"
LAST = "Last row"
ONLY = "Only rows that appear once"
KEEPS: tuple[str, ...] = (FIRST, LAST, ONLY)


def comparable(name: str, dtype: pl.DataType, trim: bool, ignore_case: bool) -> pl.Expr:
    key = pl.col(name)
    if dtype == pl.String:
        if trim:
            key = key.str.strip_chars()
        if ignore_case:
            key = key.str.to_lowercase()
    return key.alias(name)


class Unique(Tool):
    key = "unique"
    label = "Remove Duplicates"
    category = "Rows"
    icon = "unique.svg"
    summary = "Split the rows with a distinct key from their duplicates, keeping the first or last of each."
    inputs = (Port("in", "Input"),)
    outputs = (Port("unique", "Unique"), Port("duplicates", "Duplicates"))
    settings = (
        Setting("fields", "Unique by (empty means every field)", Kind.COLUMNS, port="in"),
        Setting("keep", "Keep", Kind.CHOICE, FIRST, choices=KEEPS),
        Setting("ignore_case", "Ignore case in text", Kind.BOOLEAN, False),
        Setting("trim", "Ignore spaces around text", Kind.BOOLEAN, False),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        fields = list(config["fields"]) or column_names(frame)
        require_columns(frame, fields)
        schema = frame.collect_schema()
        key = pl.struct([comparable(name, schema[name], bool(config["trim"]), bool(config["ignore_case"])) for name in fields])
        match config["keep"]:
            case "Last row":
                kept = key.is_last_distinct()
            case "Only rows that appear once":
                kept = ~key.is_duplicated()
            case _:
                kept = key.is_first_distinct()
        return {"unique": frame.filter(kept), "duplicates": frame.filter(~kept)}
