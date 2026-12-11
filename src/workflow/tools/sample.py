# docs/tools/sample.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns

FIRST = "First N"
LAST = "Last N"
SKIP = "Skip N"
SKIP_LAST = "Skip last N"
RANGE = "Range"
EVERY = "Every Nth"
ALTERNATE = "Alternate rows"
LARGEST = "Largest N"
SMALLEST = "Smallest N"
RANDOM = "Random N"
RANDOM_PERCENT = "Random percent"
MODES: tuple[str, ...] = (FIRST, LAST, SKIP, SKIP_LAST, RANGE, EVERY, ALTERNATE, LARGEST, SMALLEST, RANDOM, RANDOM_PERCENT)
MODE_LABELS: dict[str, str] = {
    FIRST: "First rows",
    LAST: "Last rows",
    SKIP: "All but the first rows",
    SKIP_LAST: "All but the last rows",
    RANGE: "Range of rows",
    EVERY: "Every Nth row",
    ALTERNATE: "Alternating rows",
    LARGEST: "Rows with the largest values",
    SMALLEST: "Rows with the smallest values",
    RANDOM: "Random rows",
    RANDOM_PERCENT: "Random percent of rows",
}
ROWS = "Rows"
PERCENT = "Percent"
COUNTED: tuple[str, ...] = (FIRST, LAST, SKIP, SKIP_LAST, LARGEST, SMALLEST, RANDOM)
RANKED: tuple[str, ...] = (LARGEST, SMALLEST)
SHIFTED: tuple[str, ...] = (RANGE, EVERY, ALTERNATE)
RANDOMISED: tuple[str, ...] = (RANDOM, RANDOM_PERCENT)


class Sample(Tool):
    key = "sample"
    label = "Keep Rows"
    category = "Rows"
    icon = "sample.svg"
    summary = "Keep the first, last, alternating, extreme or random rows, overall or within each group."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"), Port("rest", "Other rows"))
    settings = (
        Setting("mode", "Keep", Kind.CHOICE, FIRST, choices=MODES, labels=MODE_LABELS),
        Setting("n", "N", Kind.INTEGER, 100, minimum=0),
        Setting("unit", "N counts", Kind.CHOICE, ROWS, choices=(ROWS, PERCENT), visible_when=("mode", COUNTED)),
        Setting("offset", "Start at row", Kind.INTEGER, 1, minimum=1, visible_when=("mode", SHIFTED)),
        Setting("skip", "Rows to skip between", Kind.INTEGER, 1, minimum=0, visible_when=("mode", (ALTERNATE,))),
        Setting("field", "Rank by field", Kind.COLUMN, "", port="in", visible_when=("mode", RANKED)),
        Setting("ties", "Keep rows that tie with the last one", Kind.BOOLEAN, False, visible_when=("mode", RANKED)),
        Setting("group_by", "Within each group (optional)", Kind.COLUMNS, port="in"),
        Setting("seed", "Random seed", Kind.INTEGER, 1, minimum=0, visible_when=("mode", RANDOMISED)),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        mode = str(config["mode"])
        n = int(config["n"])
        if n < 0:
            raise EngineError("out_of_range", setting="N", minimum=0)
        groups = [str(name) for name in config["group_by"]]
        require_columns(frame, groups)
        position = grouped(pl.int_range(pl.len()), groups)
        size = grouped(pl.len(), groups)
        count = pl.lit(n)
        if mode == RANDOM_PERCENT or (mode in COUNTED and config["unit"] == PERCENT):
            count = (size * n / 100).ceil()
        offset = int(config["offset"]) - 1
        match mode:
            case "Last N":
                keep = position >= size - count
            case "Skip N":
                keep = position >= count
            case "Skip last N":
                keep = position < size - count
            case "Range":
                keep = (position >= offset) & (position < offset + n)
            case "Every Nth":
                if n < 1:
                    raise EngineError("out_of_range", setting="N", minimum=1)
                keep = (position >= offset) & ((position - offset) % n == 0)
            case "Alternate rows":
                if n < 1:
                    raise EngineError("out_of_range", setting="N", minimum=1)
                keep = (position >= offset) & ((position - offset) % (n + int(config["skip"])) < n)
            case "Largest N" | "Smallest N":
                field = cls.require(config, "field")
                require_columns(frame, [field])
                method = "min" if config["ties"] else "ordinal"
                keep = grouped(pl.col(field).rank(method, descending=mode == LARGEST), groups) <= count
            case "Random N" | "Random percent":
                keep = grouped(pl.int_range(pl.len()).shuffle(seed=int(config["seed"])), groups) < count
            case _:
                keep = position < count
        keep = keep.fill_null(False)
        return {"out": frame.filter(keep), "rest": frame.filter(~keep)}


def grouped(expr: pl.Expr, groups: list[str]) -> pl.Expr:
    return expr.over(groups) if groups else expr
