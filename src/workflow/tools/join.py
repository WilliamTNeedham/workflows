# docs/tools/join.md
import polars as pl

from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, column_names
from workflow.tools.join_keys import chosen, clash_renames, key_columns, read_pairs

INNER = "Inner"
LEFT_OUTER = "Left Outer"
RIGHT_OUTER = "Right Outer"
FULL_OUTER = "Full Outer"
LEFT_ANTI = "Left Anti"
RIGHT_ANTI = "Right Anti"

KIND_LABELS: dict[str, str] = {
    INNER: "Inner (matching rows only)",
    LEFT_OUTER: "Left Outer (all rows from Left)",
    RIGHT_OUTER: "Right Outer (all rows from Right)",
    FULL_OUTER: "Full Outer (all rows from both)",
    LEFT_ANTI: "Left Anti (rows only in Left)",
    RIGHT_ANTI: "Right Anti (rows only in Right)",
}
HOW: dict[str, str] = {INNER: "inner", LEFT_OUTER: "left", RIGHT_OUTER: "right", FULL_OUTER: "full"}
LEFT_MARK = "__left_mark"
RIGHT_MARK = "__right_mark"
BOTH = "Both"
LEFT_ONLY = "Left only"
RIGHT_ONLY = "Right only"


class Join(Tool):
    key = "join"
    label = "Join"
    category = "Combine"
    icon = "join.svg"
    summary = "Match rows from two inputs on key fields; unmatched rows leave by their own outputs."
    inputs = (Port("left", "Left"), Port("right", "Right"))
    outputs = (Port("joined", "Joined"), Port("left", "Left only"), Port("right", "Right only"))
    settings = (
        Setting(
            "keys",
            "Join on",
            Kind.TABLE,
            columns=(
                Setting("left", "Left field", Kind.COLUMN, "", port="left"),
                Setting("right", "Right field", Kind.COLUMN, "", port="right"),
            ),
        ),
        Setting("kind", "Join kind", Kind.CHOICE, INNER, choices=tuple(KIND_LABELS), labels=KIND_LABELS),
        Setting("ignore_case", "Ignore upper and lower case in text keys", Kind.BOOLEAN, False),
        Setting("trim", "Ignore spaces around text keys", Kind.BOOLEAN, False),
        Setting("nulls_match", "Empty keys match each other", Kind.BOOLEAN, False),
        Setting("merge_keys", "Merge each pair of key fields into the left one", Kind.BOOLEAN, False),
        Setting("left_fields", "Left fields to keep (none ticked = all)", Kind.COLUMNS, port="left"),
        Setting("right_fields", "Right fields to keep (none ticked = all)", Kind.COLUMNS, port="right"),
        Setting("prefix", "Prefix for clashing right fields", Kind.TEXT, "Right_"),
        Setting("suffix", "Suffix for clashing right fields", Kind.TEXT, ""),
        Setting("indicator", "Match status field (optional)", Kind.TEXT, ""),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        left = inputs.one("left")
        right = inputs.one("right")
        pairs = read_pairs(config["keys"], "left", "right", "Join on")
        left_exprs, right_exprs, left_keys, right_keys = key_columns(
            left, right, pairs, bool(config["ignore_case"]), bool(config["trim"])
        )
        left_schema = left.collect_schema()
        left_keep = chosen(config["left_fields"], column_names(left))
        right_keep = chosen(config["right_fields"], column_names(right))
        indicator = str(config["indicator"]).strip()
        kind = str(config["kind"])
        nulls = bool(config["nulls_match"])
        marking = bool(indicator) and kind in HOW
        left_side = left.with_columns(left_exprs).select([*left_keep, *left_keys])
        right_side = right.with_columns(right_exprs).select([*right_keep, *right_keys])
        left_only = left_side.join(
            right_side, left_on=left_keys, right_on=right_keys, how="anti", nulls_equal=nulls, maintain_order="left"
        ).select(left_keep)
        right_only = right_side.join(
            left_side, left_on=right_keys, right_on=left_keys, how="anti", nulls_equal=nulls, maintain_order="left"
        ).select(right_keep)
        if kind == LEFT_ANTI:
            return {"joined": left_only, "left": left_only, "right": right_only}
        if kind == RIGHT_ANTI:
            return {"joined": right_only, "left": left_only, "right": right_only}
        taken = set(left_keep)
        if indicator:
            taken.add(indicator)
        renames = clash_renames(taken, right_keep, str(config["prefix"]), str(config["suffix"]))
        if marking:
            left_side = left_side.with_columns(pl.lit(True).alias(LEFT_MARK))
            right_side = right_side.with_columns(pl.lit(True).alias(RIGHT_MARK))
        joined = left_side.join(
            right_side.rename(renames),
            left_on=left_keys,
            right_on=right_keys,
            how=HOW[kind],
            nulls_equal=nulls,
            coalesce=False,
            maintain_order="right_left" if kind == RIGHT_OUTER else "left_right",
        )
        columns = [renames.get(name, name) for name in right_keep]
        merged: list[pl.Expr] = []
        if config["merge_keys"]:
            for first, second in pairs:
                if first in left_keep and second in right_keep:
                    other = renames.get(second, second)
                    merged.append(pl.coalesce(pl.col(first), pl.col(other).cast(left_schema[first], strict=False)).alias(first))
                    columns.remove(other)
        if merged:
            joined = joined.with_columns(merged)
        if marking:
            both = pl.col(LEFT_MARK).is_not_null() & pl.col(RIGHT_MARK).is_not_null()
            status = pl.when(both).then(pl.lit(BOTH)).when(pl.col(LEFT_MARK).is_not_null()).then(pl.lit(LEFT_ONLY))
            joined = joined.with_columns(status.otherwise(pl.lit(RIGHT_ONLY)).alias(indicator))
            columns.append(indicator)
        return {"joined": joined.select([*left_keep, *columns]), "left": left_only, "right": right_only}
