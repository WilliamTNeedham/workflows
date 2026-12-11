# docs/tools/find_replace.md
import re

import polars as pl

from workflow.engine.datatypes import is_nested, restore
from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns

PART = "Part of the text"
WHOLE = "Whole value"
PATTERN = "Pattern (regular expression)"
START = "Start of the text"
END = "End of the text"
LOOKUP = "From a lookup table"
MODES: tuple[str, ...] = (PART, WHOLE, PATTERN, START, END, LOOKUP)
SEARCHED: tuple[str, ...] = (PART, WHOLE, PATTERN, START, END)
IGNORE_CASE = "(?i)"
REASON = "error: "


def check_pattern(pattern: str) -> None:
    try:
        pl.select(pl.lit("").str.contains(pattern))
    except Exception as error:
        reason = next((line[len(REASON):] for line in str(error).splitlines() if line.startswith(REASON)), "")
        raise EngineError("bad_pattern", pattern=pattern, text=reason or "it does not parse") from error


def regex_of(mode: str, find: str, match_case: bool) -> str:
    pattern = find if mode == PATTERN else re.escape(find)
    if not match_case:
        pattern = IGNORE_CASE + pattern
    check_pattern(pattern)
    return pattern


def matches(column: pl.Expr, mode: str, find: str, match_case: bool) -> pl.Expr:
    probe = column if match_case else column.str.to_lowercase()
    wanted = find if match_case else find.lower()
    match mode:
        case "Whole value":
            return probe == wanted
        case "Start of the text":
            return probe.str.starts_with(wanted)
        case "End of the text":
            return probe.str.ends_with(wanted)
        case "Part of the text":
            return probe.str.contains(wanted, literal=True)
    return column.str.contains(regex_of(mode, find, match_case))


def replacement(column: pl.Expr, mode: str, find: str, replace: str, match_case: bool) -> pl.Expr:
    if mode in (WHOLE, START, END):
        found = matches(column, mode, find, match_case)
        if mode == START:
            return pl.when(found).then(pl.concat_str(pl.lit(replace), column.str.slice(len(find)))).otherwise(column)
        if mode == END:
            return pl.when(found).then(pl.concat_str(column.str.slice(0, column.str.len_chars() - len(find)), pl.lit(replace))).otherwise(column)
        return pl.when(found).then(pl.lit(replace)).otherwise(column)
    if mode == PART and match_case:
        return column.str.replace_all(find, replace, literal=True)
    written = replace if mode == PATTERN else replace.replace("$", "$$")
    return column.str.replace_all(regex_of(mode, find, match_case), written)


def lookup_pairs(frame: pl.LazyFrame, find: str, replace: str, match_case: bool) -> tuple[list[str], list[str | None]]:
    pairs = frame.select(pl.col(find).cast(pl.String).alias("find"), pl.col(replace).cast(pl.String).alias("replace")).collect()
    found: dict[str, str | None] = {}
    for old, new in pairs.iter_rows():
        if old is not None:
            found.setdefault(old if match_case else old.lower(), new)
    return list(found), list(found.values())


def lookup(column: pl.Expr, olds: list[str], news: list[str | None], match_case: bool) -> pl.Expr:
    key = column if match_case else column.str.to_lowercase()
    mapped = key.replace_strict(olds, news, default=None, return_dtype=pl.String) if olds else key
    return pl.when(key.is_in(olds).fill_null(False)).then(mapped).otherwise(column)


class FindReplace(Tool):
    key = "find_replace"
    label = "Replace Values"
    category = "Clean Up"
    icon = "find_replace.svg"
    summary = "Replace text or values in fields: part of the text, whole values, a pattern, the start or end, or from a lookup table."
    inputs = (Port("in", "Input"), Port("table", "Lookup table", optional=True))
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Fields (none ticked = every text field)", Kind.COLUMNS, port="in"),
        Setting("mode", "Match", Kind.CHOICE, PART, choices=MODES),
        Setting("find", "Find", Kind.TEXT, "", visible_when=("mode", SEARCHED)),
        Setting("replace", "Replace with", Kind.TEXT, "", visible_when=("mode", SEARCHED)),
        Setting("to_null", "Replace with null instead", Kind.BOOLEAN, False, visible_when=("mode", SEARCHED)),
        Setting("lookup_find", "Lookup field to find", Kind.COLUMN, "", port="table", visible_when=("mode", (LOOKUP,))),
        Setting("lookup_replace", "Lookup field to replace with", Kind.COLUMN, "", port="table", visible_when=("mode", (LOOKUP,))),
        Setting("match_case", "Match case", Kind.BOOLEAN, True),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        mode = str(config["mode"])
        find = str(config["find"])
        match_case = bool(config["match_case"])
        pairs: tuple[list[str], list[str | None]] = ([], [])
        if mode == LOOKUP:
            if not inputs.has("table"):
                raise EngineError("input_not_connected", port=cls.input_port("table").label)
            table = inputs.one("table")
            key, value = cls.require(config, "lookup_find"), cls.require(config, "lookup_replace")
            require_columns(table, [key, value])
            pairs = lookup_pairs(table, key, value, match_case)
        elif not find and mode != WHOLE:
            raise EngineError("missing_setting", setting="Find")
        chosen = [str(name) for name in config["fields"]] or [n for n, t in schema.items() if t == pl.String]
        changes: list[pl.Expr] = []
        for name in chosen:
            if name not in schema:
                raise EngineError("missing_column", column=name)
            dtype = schema[name]
            if is_nested(dtype):
                raise EngineError("nested_field", field=name)
            text = pl.col(name) if dtype == pl.String else pl.col(name).cast(pl.String)
            if mode != LOOKUP and config["to_null"]:
                column = pl.when(matches(text, mode, find, match_case)).then(None).otherwise(pl.col(name))
                changes.append(column.alias(name))
                continue
            if mode == LOOKUP:
                column = lookup(text, *pairs, match_case)
            else:
                column = replacement(text, mode, find, str(config["replace"]), match_case)
            if dtype != pl.String and mode in (WHOLE, LOOKUP):
                column = restore(column, dtype)
            changes.append(column.alias(name))
        return {"out": frame.with_columns(changes) if changes else frame}
