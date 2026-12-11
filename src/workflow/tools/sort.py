# docs/tools/sort.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns

ASCENDING = "Ascending"
DESCENDING = "Descending"
DEFAULT = "Default"
FIRST = "First"
LAST = "Last"
CASE_SENSITIVE = "Case sensitive"
IGNORE_CASE = "Ignore case"
NATURAL = "Natural"
NATURAL_IGNORE_CASE = "Natural, ignore case"
TEXT_ORDERS: tuple[str, ...] = (CASE_SENSITIVE, IGNORE_CASE, NATURAL, NATURAL_IGNORE_CASE)
NUMBER_WIDTH = 20
NUMBER_START = r"^\d"
PARTS = r"\d+|\D+"


def natural(text: pl.Expr) -> pl.Expr:
    padded = pl.when(pl.element().str.contains(NUMBER_START)).then(pl.element().str.zfill(NUMBER_WIDTH)).otherwise(pl.element())
    return text.str.extract_all(PARTS).list.eval(padded).list.join("")


def sort_key(name: str, dtype: pl.DataType, text: str) -> pl.Expr:
    key = pl.col(name)
    if dtype != pl.String or text == CASE_SENSITIVE:
        return key
    if text in (IGNORE_CASE, NATURAL_IGNORE_CASE):
        key = key.str.to_lowercase()
    if text in (NATURAL, NATURAL_IGNORE_CASE):
        key = natural(key)
    return key


class Sort(Tool):
    key = "sort"
    label = "Sort Rows"
    category = "Rows"
    icon = "sort.svg"
    summary = "Order rows by one or more fields, with control over text case, numbers inside text and nulls."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting(
            "fields",
            "Sort by",
            Kind.TABLE,
            columns=(
                Setting("field", "Field", Kind.COLUMN, "", port="in"),
                Setting("order", "Order", Kind.CHOICE, ASCENDING, choices=(ASCENDING, DESCENDING)),
                Setting("text", "Text", Kind.CHOICE, CASE_SENSITIVE, choices=TEXT_ORDERS),
                Setting("nulls", "Nulls", Kind.CHOICE, DEFAULT, choices=(DEFAULT, FIRST, LAST)),
            ),
        ),
        Setting("nulls_last", "Put nulls last unless a field says otherwise", Kind.BOOLEAN, True),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        rows = [row for row in config["fields"] if str(row.get("field", "")).strip()]
        if not rows:
            raise EngineError("missing_setting", setting="Sort by")
        fields = [str(row["field"]).strip() for row in rows]
        require_columns(frame, fields)
        schema = frame.collect_schema()
        default_last = bool(config["nulls_last"])
        keys = [sort_key(name, schema[name], str(row.get("text", CASE_SENSITIVE))) for name, row in zip(fields, rows)]
        nulls_last = [default_last if row.get("nulls", DEFAULT) == DEFAULT else row.get("nulls") == LAST for row in rows]
        return {
            "out": frame.sort(
                keys,
                descending=[row.get("order") == DESCENDING for row in rows],
                nulls_last=nulls_last,
                maintain_order=True,
            )
        }
