# docs/spark/emitters.md
import re
import unicodedata
from datetime import date, datetime
from itertools import chain as chained

import polars as pl

from workflow.engine.tool import Config
from workflow.spark.code import Doc, Text, call, chain, comprehension, items, join, method, py
from workflow.spark.emitters.columns import TIME_OF_DAY, type_cast
from workflow.spark.emitters.common import AFTER, BEFORE, STEP, block, fields_of, frame_of, function, names, per_field, window, with_columns
from workflow.spark.emitters.rows import fresh
from workflow.spark.expr import Expr, binary, code, col, either, f, lit, negate, raw, ref, when
from workflow.spark.formula import regex_literal
from workflow.spark.notebook import Step
from workflow.spark.patterns import java
from workflow.spark.types import is_date, is_datetime, is_integer, is_text, spark_type
from workflow.tools import auto_field as detect
from workflow.tools import cleanse as tidying
from workflow.tools import date_formats as dates
from workflow.tools import date_time as converting
from workflow.tools import fill as filling
from workflow.tools import find_replace as replacing
from workflow.tools.conditions import family, parse

WEEKDAY = r"^\p{L}+,\s*"
INFINITY = code('float("inf")')
SHORT = re.compile(r"\b(dd|MM|HH|hh)\b")
TIMES = [" H:mm[:ss][.SSSSSS]", "'T'H:mm:ss[.SSSSSS]", " h:mm[:ss] a"]
CLOCKS = ["H:mm[:ss][.SSSSSS]", "h:mm[:ss] a"]
EXCEL_DAYS = 25_569
DAY_MICROS = 86_400_000_000
PIECE = 80
SAFE_TYPES: frozenset[str] = frozenset({"int", "bigint", "double", "string", "boolean", "date", "timestamp"})


def accent_table() -> tuple[str, str]:
    accented: list[str] = []
    plain: list[str] = []
    for point in chained(range(0xC0, 0x250), range(0x1E00, 0x1F00)):
        char = chr(point)
        base = "".join(part for part in unicodedata.normalize("NFKD", char) if not unicodedata.combining(part))
        if len(base) == 1 and base != char:
            accented.append(char)
            plain.append(base)
    return "".join(accented), "".join(plain)


ACCENTED, UNACCENTED = accent_table()


def typed_literal(value: object, dtype: pl.DataType) -> Expr:
    kind = spark_type(dtype)
    if isinstance(value, datetime):
        return lit(value.isoformat(sep=" ")).cast(kind)
    if isinstance(value, date):
        return lit(value.isoformat()).cast(kind)
    if kind in SAFE_TYPES and not (kind in ("int", "bigint") and isinstance(value, float)):
        return lit(value)
    return lit(value).cast(kind)


def scalar(value: Expr, dtype: pl.DataType) -> Expr:
    return value if spark_type(dtype) in SAFE_TYPES else value.cast(spark_type(dtype))


def whole(value: Expr, dtype: pl.DataType) -> Expr:
    if is_integer(dtype):
        return f("bround", value).cast(spark_type(dtype))
    return value if spark_type(dtype) == "double" else value.cast(spark_type(dtype))


def long_text(value: str) -> Doc:
    pieces = [py(value[start : start + PIECE]) for start in range(0, len(value), PIECE)]
    if len(pieces) == 1:
        return Text(pieces[0])
    return Text("(\n" + "\n".join(STEP + piece for piece in pieces) + "\n)")


def coalesced(body: Doc, *clauses: str) -> Expr:
    return code(call("F.coalesce", comprehension("*[", body, *clauses, tail="]")))


def java_escaped(pattern: str) -> str:
    return "".join(char if char.isprintable() else "\\u" + hex(ord(char))[2:].zfill(4) for char in pattern)


class Dates:
    def __init__(self, step: Step) -> None:
        self.step = step
        self.made: dict[str, str] = {}

    def listed(self, word: str, values: list[str]) -> str:
        if word not in self.made:
            name = self.step.local(word)
            self.step.code.assign(name, items([py(value) for value in values]))
            self.made[word] = name
        return self.made[word]

    def days(self, order: str) -> str:
        chosen = dates.DATE_READ[order] if order in (dates.YEAR_FIRST, dates.LONG) else (*dates.DATE_READ[order], *dates.DATE_READ[dates.YEAR_FIRST])
        return self.listed("formats", [SHORT.sub(lambda found: found.group()[0], java(pattern)) for pattern in chosen if "%A" not in pattern])

    def prepared(self, value: Expr, order: str) -> Expr:
        return f("regexp_replace", value, py(WEEKDAY), py("")) if order == dates.LONG else value

    def date(self, value: Expr, order: str) -> Expr:
        if order not in dates.DATE_READ:
            return f("to_date", value)
        days = self.days(order)
        return coalesced(join("F.to_date(", self.prepared(value, order).doc, ", pattern)"), "for pattern in " + days)

    def datetime(self, value: Expr, order: str) -> Expr:
        if order not in dates.DATE_READ:
            return f("to_timestamp", value)
        days = self.days(order)
        times = self.listed("times", TIMES)
        made = self.prepared(value, order).doc
        return coalesced(join("F.to_timestamp(", made, ", day + time)"), "for day in " + days, "for time in " + times)

    def time(self, value: Expr) -> Expr:
        clocks = self.listed("clocks", CLOCKS)
        parsed = coalesced(join("F.to_timestamp(", value.doc, ", clock)"), "for clock in " + clocks)
        return f("date_format", parsed, py(TIME_OF_DAY))


def text_steps(config: Config, value: Expr, accents: tuple[str, str] | None) -> Expr:
    if config["line_breaks"]:
        value = f("regexp_replace", value, py(java_escaped(tidying.LINE_BREAKS)), py(" "))
    if config["nonprinting"]:
        value = f("regexp_replace", value, py(tidying.NON_PRINTING), py(""))
    removed = tidying.removals(config)
    if removed:
        value = f("regexp_replace", value, py("|".join(removed)), py(""))
    if accents is not None:
        value = f("translate", value, *accents)
    if config["collapse"]:
        value = f("regexp_replace", value, py(r"\s+"), py(" "))
    if config["trim"]:
        value = f("trim", value)
    match config["case"]:
        case "Upper":
            value = f("upper", value)
        case "Lower":
            value = f("lower", value)
        case "Title":
            value = f("initcap", value)
        case "Sentence":
            lowered = f("lower", value)
            value = f("concat", f("upper", f("substring", lowered, "1", "1")), f("substr", lowered, lit(2)))
    if config["empty_to_null"]:
        value = f("nullif", value, lit(""))
    if config["blank_nulls"]:
        value = f("coalesce", value, lit(""))
    return value


def filled(name: str, dtype: pl.DataType) -> Expr:
    if dtype == pl.String:
        return binary("!=", f("trim", col(name)), raw(""))
    return col(name).method("isNotNull")


def clean_values(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    fields = fields_of(schema, names(config["fields"]) or schema.names())
    accents: tuple[str, str] | None = None
    if config["accents"] and any(schema[name] == pl.String for name in fields):
        accented, plain = step.local("accented"), step.local("plain")
        step.code.assign(accented, long_text(ACCENTED))
        step.code.assign(plain, long_text(UNACCENTED))
        accents = (accented, plain)

    def build(name: str, base: Expr) -> Expr | None:
        dtype = schema[name]
        value = base
        if dtype == pl.String:
            value = text_steps(config, base, accents)
        elif dtype.is_float() and config["nan_nulls"]:
            value = when([(binary("<", f("abs", base), INFINITY), base)], None)
        if dtype.is_numeric() and config["zero_nulls"]:
            value = f("coalesce", value, typed_literal(0, dtype))
        return None if value is base else value

    ops = per_field(fields, build)
    if config["drop_empty_rows"] and fields:
        ops.append(method("filter", either([filled(name, schema[name]) for name in fields]).doc))
    if config["drop_empty_columns"] and fields:
        kept = step.out_schema("out")
        dropped = [name for name in fields if name not in kept]
        if dropped:
            ops.append(method("drop", *(py(name) for name in dropped)))
    frame = step.frame("in")
    step.set("out", chain(frame, *ops) if ops else Text(frame))


def flags(match_case: bool) -> str:
    return "" if match_case else replacing.IGNORE_CASE


def pattern_of(mode: str, find: str, match_case: bool) -> str:
    return flags(match_case) + (find if mode == replacing.PATTERN else regex_literal(find))


def plain_replacement(text: str) -> str:
    return text.replace("\\", "\\\\").replace("$", "\\$")


def matched(text: Expr, mode: str, find: str, match_case: bool) -> Expr:
    probe = text if match_case else f("lower", text)
    wanted = find if match_case else find.lower()
    match mode:
        case replacing.WHOLE:
            return binary("==", probe, raw(wanted))
        case replacing.START:
            return probe.method("startswith", py(wanted))
        case replacing.END:
            return probe.method("endswith", py(wanted))
        case replacing.PART:
            return probe.method("contains", py(wanted))
    return text.method("rlike", py(pattern_of(mode, find, match_case)))


def replaced(text: Expr, mode: str, find: str, replace: str, match_case: bool) -> Expr:
    match mode:
        case replacing.WHOLE:
            return when([(matched(text, mode, find, match_case), raw(replace))], text)
        case replacing.START:
            return f("regexp_replace", text, py(flags(match_case) + "^" + regex_literal(find)), py(plain_replacement(replace)))
        case replacing.END:
            return f("regexp_replace", text, py(flags(match_case) + regex_literal(find) + r"\z"), py(plain_replacement(replace)))
        case replacing.PART if match_case:
            return f("replace", text, lit(find), lit(replace))
    written = replace if mode == replacing.PATTERN else plain_replacement(replace)
    return f("regexp_replace", text, py(pattern_of(mode, find, match_case)), py(written))


def restore(value: Expr, dtype: pl.DataType) -> Expr:
    if dtype == pl.Boolean:
        return type_cast(value, "Boolean", pl.String())[0]
    if is_date(dtype):
        return f("to_date", value)
    if is_datetime(dtype):
        return f("to_timestamp", value)
    if spark_type(dtype) == "string":
        return value
    return value.cast(spark_type(dtype))


def lookup_map(step: Step, match_case: bool) -> str:
    table = step.frame("table")
    schema = step.schema("table")
    key, value = step.require("lookup_find"), step.require("lookup_replace")
    old = col(key) if is_text(schema[key]) else col(key).cast("string")
    new = col(value) if is_text(schema[value]) else col(value).cast("string")
    rows = step.local("rows")
    pairs = step.local("pairs")
    found = step.local("map")
    step.code.assign(rows, chain(table, method("where", col(key).method("isNotNull").doc), method("select", (old if match_case else f("lower", old)).doc, new.doc), method("collect")))
    step.code.assign(pairs, call("dict", call("reversed", rows)))
    step.code.assign(found, call("F.create_map", comprehension("*[", "F.lit(part)", "for pair in " + pairs + ".items()", "for part in pair", tail="]")))
    return found


def replace_values(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    mode = str(config["mode"])
    find = str(config["find"])
    replace = str(config["replace"])
    match_case = bool(config["match_case"])
    fields = names(config["fields"]) or [name for name, dtype in schema.items() if dtype == pl.String]
    found = lookup_map(step, match_case) if mode == replacing.LOOKUP else ""

    def build(name: str, base: Expr) -> Expr:
        dtype = schema[name]
        text = base if dtype == pl.String else base.cast("string")
        if mode != replacing.LOOKUP and config["to_null"]:
            return when([(matched(text, mode, find, match_case), raw(None))], base)
        if mode == replacing.LOOKUP:
            key = text if match_case else f("lower", text)
            value = when([(f("map_contains_key", code(found), key), f("element_at", code(found), key))], text)
        else:
            value = replaced(text, mode, find, replace, match_case)
        if dtype != pl.String and mode in (replacing.WHOLE, replacing.LOOKUP):
            value = restore(value, dtype)
        return value

    ops = per_field(fields, build)
    frame = step.frame("in")
    step.set("out", chain(frame, *ops) if ops else Text(frame))


def missing(base: Expr, dtype: pl.DataType, config: Config) -> Expr | None:
    if config["blanks"] and dtype == pl.String:
        return when([(binary("!=", f("trim", base), raw("")), base)], None)
    if config["nan"] and dtype.is_float():
        return f("nanvl", base, lit(None))
    return None


def over(value: Expr, spec: str) -> Expr:
    return code(join(value.doc, method("over", spec)))


def ignoring(name: str, value: Expr) -> Expr:
    return code(call("F." + name, value.doc, ignorenulls="True"))


def spread(step: Step, schema: pl.Schema, fields: list[str], groups: list[str], direction: str) -> tuple[list[Doc], list[Doc]]:
    row = fresh(schema, "_row")
    limit = int(step.config["limit"])
    rows = window(step, groups, py(row))
    before = after = ""
    if direction != filling.UP:
        before = step.local("before")
        step.code.assign(before, frame_of(rows, (str(-limit), "Window.currentRow") if limit else BEFORE))
    if direction != filling.DOWN:
        after = step.local("after")
        step.code.assign(after, frame_of(rows, ("Window.currentRow", str(limit)) if limit else AFTER))

    def build(name: str, base: Expr) -> Expr:
        down = over(ignoring("last", base), before) if before else None
        up = over(ignoring("first", base), after) if after else None
        if down is not None and up is not None:
            return f("coalesce", down, up)
        return down or up or base

    start = [method("withColumn", py(row), "F.monotonically_increasing_id()")]
    return start, [*per_field(fields, build), method("drop", py(row))]


def interpolate(step: Step, schema: pl.Schema, fields: list[str], groups: list[str]) -> tuple[list[Doc], list[Doc]]:
    row = fresh(schema, "_row")
    position = fresh(schema, "_position")
    rows = step.local("rows")
    before = step.local("before")
    after = step.local("after")
    step.code.assign(rows, window(step, groups, py(row)))
    step.code.assign(before, frame_of(rows, BEFORE))
    step.code.assign(after, frame_of(rows, AFTER))
    step.code.line(Text(""))
    helper = step.function("interpolate")
    block(
        step,
        function(
            helper,
            "value",
            [
                "known = F.when(value.isNotNull(), F.col(" + py(position) + "))",
                "start = F.last(known, ignorenulls=True).over(" + before + ")",
                "end = F.first(known, ignorenulls=True).over(" + after + ")",
                "low = F.last(value, ignorenulls=True).over(" + before + ")",
                "high = F.first(value, ignorenulls=True).over(" + after + ")",
                "share = (F.col(" + py(position) + ") - start) / (end - start)",
                "return F.coalesce(value, low + (high - low) * share)",
            ],
        ),
    )

    def build(name: str, base: Expr) -> Expr:
        return whole(code(call(helper, base.doc)), schema[name])

    start = [
        method("withColumn", py(row), "F.monotonically_increasing_id()"),
        method("withColumn", py(position), join("F.row_number().over(", rows, ")")),
    ]
    return start, [*per_field(fields, build), method("drop", py(row), py(position))]


STATISTICS: dict[str, str] = {filling.MEAN: "avg", filling.MEDIAN: "median", filling.LOWEST: "min", filling.HIGHEST: "max"}


def statistic(base: Expr, dtype: pl.DataType, direction: str, spec: str = "") -> Expr:
    found = f(STATISTICS[direction], base)
    if spec:
        found = over(found, spec)
    return whole(found, dtype) if direction in (filling.MEAN, filling.MEDIAN) else found


def grouped_statistics(step: Step, schema: pl.Schema, fields: list[str], groups: list[str], direction: str) -> list[Doc]:
    spec = step.local("groups")
    step.code.assign(spec, window(step, groups))
    if direction != filling.MODE:
        return per_field(fields, lambda name, base: f("coalesce", base, statistic(base, schema[name], direction, spec)))
    count = fresh(schema, "_count")
    ops: list[Doc] = []
    for name in fields:
        ranked = f("struct", negate(col(count)).alias("rank"), col(name).alias("value"))
        partition = call("Window.partitionBy", *(ref(group) for group in groups), ref(name))
        ops.append(method("withColumn", py(count), join(f("count", col(name)).doc, method("over", partition))))
        ops.append(method("withColumn", py(name), f("coalesce", col(name), code(join(over(f("min", ranked), spec).doc, '["value"]'))).doc))
    ops.append(method("drop", py(count)))
    return ops


def collected_statistics(step: Step, source: str, schema: pl.Schema, fields: list[str], direction: str) -> list[Doc]:
    if direction != filling.MODE:
        stats = step.local("stats")
        measured = [statistic(col(name), schema[name], direction).alias(name).doc for name in fields]
        step.code.assign(stats, chain(source, method("agg", *measured), method("first")))
        return per_field(fields, lambda name, base: f("coalesce", base, scalar(code(call("F.lit", stats + "[" + py(name) + "]")), schema[name])))
    count = fresh(schema, "_count")
    found: dict[str, str] = {}
    for name in fields:
        local = step.local("mode_" + name)
        ranked = f("struct", negate(col(count)).alias("rank"), col(name).alias("value"))
        counted = method("agg", f("count", col(name)).alias(count).doc)
        picked = method("agg", code(join(f("min", ranked).doc, '["value"]')).doc)
        step.code.assign(local, join(chain(source, method("groupBy", py(name)), counted, picked, method("first")), "[0]"))
        found[name] = local
    return per_field(fields, lambda name, base: f("coalesce", base, scalar(code(call("F.lit", found[name])), schema[name])))


def fill_missing(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    groups = names(config["group_by"])
    chosen = names(config["fields"])
    fields = [name for name in chosen or [name for name in schema.names() if name not in groups] if filling.suits(str(config["direction"]), schema[name])]
    direction = str(config["direction"])
    converted = per_field(fields, lambda name, base: missing(base, schema[name], config))
    match direction:
        case filling.VALUE:

            def build(name: str, base: Expr) -> Expr:
                value = parse(str(config["value"]), schema[name], family(schema[name]), name)
                return f("coalesce", base, typed_literal(value, schema[name]))

            step.set("out", chain(step.frame("in"), *converted, *per_field(fields, build)))
        case filling.DOWN | filling.UP | filling.BOTH:
            start, rest = spread(step, schema, fields, groups, direction)
            step.set("out", chain(step.frame("in"), *start, *converted, *rest))
        case filling.INTERPOLATE:
            start, rest = interpolate(step, schema, fields, groups)
            step.set("out", chain(step.frame("in"), *start, *converted, *rest))
        case _ if groups:
            step.set("out", chain(step.frame("in"), *converted, *grouped_statistics(step, schema, fields, groups, direction)))
        case _:
            source = step.frame("in")
            if converted:
                prepared = step.local("prepared")
                step.code.assign(prepared, chain(source, *converted)).cache = True
                source = prepared
            else:
                step.frame("in")
            ops = collected_statistics(step, source, schema, fields, direction)
            step.set("out", chain(source, *ops))


def numeric_text(value: Expr, config: Config) -> Expr:
    if config["currency"]:
        value = f("regexp_replace", value, py(detect.CURRENCY), py(""))
    match config["number_format"]:
        case detect.COMMA_THOUSANDS:
            return f("translate", value, py(","), py(""))
        case detect.DOT_THOUSANDS:
            return f("translate", value, py(",."), py("."))
        case detect.SPACE_THOUSANDS:
            return f("translate", f("regexp_replace", value, py(detect.SPACES), py("")), py(","), py("."))
    return value


def detected(reader: Dates, value: Expr, target: pl.DataType, config: Config) -> Expr:
    order = str(config["date_order"])
    if target == pl.Boolean:
        lowered = f("lower", f("trim", value))
        return when([(lowered.method("isin", py("true"), py("yes")), raw(True)), (lowered.method("isin", py("false"), py("no")), raw(False))], None)
    if target.is_numeric():
        return numeric_text(value, config).cast(spark_type(target))
    if target == pl.Date:
        return reader.date(f("trim", value), order)
    if is_datetime(target):
        return reader.datetime(f("trim", value), order)
    return reader.time(f("trim", value))


def detect_types(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    chosen = names(config["fields"]) or [name for name, dtype in schema.items() if dtype == pl.String]
    kept = step.out_schema("out")
    reader = Dates(step)
    pairs = [(name, detected(reader, col(name), kept[name], config)) for name in chosen if kept[name] != pl.String]
    frame = step.frame("in")
    if not pairs:
        step.set("out", Text(frame))
        return
    step.set("out", chain(frame, with_columns(pairs)))


def from_number(value: Expr, dtype: pl.DataType, config: Config) -> Expr:
    origin, factor = converting.ORIGINS[str(config["epoch"])]
    number = value.cast("double") if is_text(dtype) else value
    micros = f("round", binary("*", number, raw(factor))).cast("bigint")
    offset = int((origin - datetime(1970, 1, 1)).total_seconds()) * 1_000_000
    if offset:
        micros = binary("-", micros, raw(-offset))
    moment = f("timestamp_micros", micros)
    match config["target"]:
        case "Date":
            return f("to_date", moment)
        case "Time":
            return f("date_format", moment, py(TIME_OF_DAY))
    return moment


def to_number(value: Expr, dtype: pl.DataType, config: Config) -> Expr:
    moment = f("to_timestamp", value) if is_date(dtype) else value
    zone = getattr(dtype, "time_zone", None)
    if zone:
        moment = f("from_utc_timestamp", moment, py(zone))
    match config["epoch"]:
        case converting.UNIX_SECONDS:
            return f("unix_seconds", moment)
        case converting.UNIX_MILLISECONDS:
            return f("unix_millis", moment)
    return binary("+", binary("/", f("unix_micros", moment), raw(DAY_MICROS)), raw(EXCEL_DAYS))


def retyped(value: Expr, target: str) -> Expr:
    match target:
        case "Date":
            return f("to_date", value)
        case "Time":
            return f("date_format", value, py(TIME_OF_DAY))
    return value.cast("timestamp")


def zoned(value: Expr, dtype: pl.DataType, config: Config) -> Expr:
    origin = str(config["zone"]).strip()
    target = str(config["to_zone"]).strip()
    own = getattr(dtype, "time_zone", None)
    if own is None and not target:
        return value
    instant = value if own is not None or not origin else f("to_utc_timestamp", value, py(origin))
    if not config["drop_zone"]:
        return instant
    shown = target or own or origin or "UTC"
    return instant if shown == "UTC" else f("from_utc_timestamp", instant, py(shown))


def to_temporal(reader: Dates, text: Expr, config: Config) -> Expr:
    target = str(config["target"])
    pattern = converting.pattern_for(config, None)
    if pattern is not None:
        written = py(java(pattern))
        match target:
            case "Datetime":
                return f("to_timestamp", text, written)
            case "Time":
                return f("date_format", f("to_timestamp", text, written), py(TIME_OF_DAY))
        return f("to_date", text, written)
    style = str(config["style"])
    order = dates.AUTO if style == dates.CUSTOM else style if style in dates.ORDERS else "Long"
    match target:
        case "Datetime":
            return reader.datetime(text, order)
        case "Time":
            return reader.time(text)
    return reader.date(text, order)


def as_text(value: Expr, dtype: pl.DataType, config: Config) -> Expr:
    pattern = converting.pattern_for(config, dtype) or converting.default_format(dtype)
    if dtype == pl.Time:
        if pattern == converting.default_format(dtype):
            return value
        return f("date_format", f("to_timestamp", value, py(TIME_OF_DAY)), py(java(pattern)))
    if dtype.base_type() == pl.Duration:
        return value.cast("string")
    return f("date_format", value, py(java(pattern)))


def convert_dates(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    field = step.require("field")
    dtype = schema[field]
    value = col(field)
    match config["direction"]:
        case converting.TO_TEXT:
            converted = as_text(value, dtype, config)
        case converting.FROM_NUMBER:
            converted = from_number(value, dtype, config)
        case converting.TO_NUMBER:
            converted = to_number(value, dtype, config)
        case converting.RETYPE:
            converted = retyped(value, str(config["target"]))
        case converting.ZONE:
            converted = zoned(value, dtype, config)
        case _:
            converted = to_temporal(Dates(step), f("trim", value), config)
    output = str(config["output"]).strip() or field
    step.set("out", chain(step.frame("in"), method("withColumn", py(output), converted.column().doc)))


CLEAN_EMITTERS = {
    "cleanse": clean_values,
    "find_replace": replace_values,
    "fill": fill_missing,
    "auto_field": detect_types,
    "date_time": convert_dates,
}
