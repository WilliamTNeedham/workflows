# docs/tools/lookup.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, column_names
from workflow.tools.join_keys import chosen, clash_renames, key_columns, read_pairs

FIRST = "Use the first match"
LAST = "Use the last match"
ALL = "Keep every match (adds rows)"
FOUND_MARK = "__found_mark"


class Lookup(Tool):
    key = "lookup"
    label = "Lookup"
    category = "Combine"
    icon = "lookup.svg"
    summary = "Add fields from a lookup table to each input row, keeping every input row."
    inputs = (Port("in", "Input"), Port("lookup", "Lookup"))
    outputs = (Port("out", "Output"),)
    settings = (
        Setting(
            "keys",
            "Match on",
            Kind.TABLE,
            columns=(
                Setting("field", "Input field", Kind.COLUMN, "", port="in"),
                Setting("lookup", "Lookup field", Kind.COLUMN, "", port="lookup"),
            ),
        ),
        Setting("bring", "Fields to bring in (none ticked = all but the lookup fields)", Kind.COLUMNS, port="lookup"),
        Setting("several", "If several lookup rows match", Kind.CHOICE, FIRST, choices=(FIRST, LAST, ALL)),
        Setting("ignore_case", "Ignore upper and lower case in text keys", Kind.BOOLEAN, False),
        Setting("trim", "Ignore spaces around text keys", Kind.BOOLEAN, False),
        Setting("prefix", "Prefix for clashing lookup fields", Kind.TEXT, "Lookup_"),
        Setting("suffix", "Suffix for clashing lookup fields", Kind.TEXT, ""),
        Setting("found", "Found field (optional)", Kind.TEXT, ""),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        table = inputs.one("lookup")
        pairs = read_pairs(config["keys"], "field", "lookup", "Match on")
        frame_exprs, table_exprs, frame_keys, table_keys = key_columns(
            frame, table, pairs, bool(config["ignore_case"]), bool(config["trim"])
        )
        own = column_names(frame)
        names = column_names(table)
        keyed = {second for _, second in pairs}
        bring = chosen(config["bring"], names) if config["bring"] else [name for name in names if name not in keyed]
        if not bring:
            raise EngineError("missing_setting", setting="Fields to bring in")
        found = str(config["found"]).strip()
        taken = set(own)
        if found:
            taken.add(found)
        renames = clash_renames(taken, bring, str(config["prefix"]), str(config["suffix"]))
        side = table.with_columns(table_exprs).select([*bring, *table_keys])
        several = str(config["several"])
        if several != ALL:
            side = side.unique(subset=table_keys, keep="first" if several == FIRST else "last", maintain_order=True)
        if found:
            side = side.with_columns(pl.lit(True).alias(FOUND_MARK))
        joined = frame.with_columns(frame_exprs).join(
            side.rename(renames),
            left_on=frame_keys,
            right_on=table_keys,
            how="left",
            coalesce=False,
            maintain_order="left",
        )
        columns = [*own, *(renames.get(name, name) for name in bring)]
        if found:
            joined = joined.with_columns(pl.col(FOUND_MARK).is_not_null().alias(found))
            columns.append(found)
        return {"out": joined.select(columns)}
