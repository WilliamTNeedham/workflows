# docs/spark/emitters.md
from datetime import date, datetime, time

import polars as pl

from workflow.engine.messages import EngineError
from workflow.spark.code import Doc, Statement, Text, call, chain, join, method, py
from workflow.spark.emitters.common import WINDOW, fields_of, names
from workflow.spark.expr import Expr, binary, code, col, either, every, f, invert, raw, ref
from workflow.spark.formula import translate
from workflow.spark.notebook import Step
from workflow.spark.types import is_text
from workflow.tools import sample as sample_tool
from workflow.tools import sort as sort_tool
from workflow.tools import unique as unique_tool
from workflow.tools.conditions import BY_KEY, OR, Arity, Family, family, parse
from workflow.tools.filter import EXPRESSION


def fresh(schema: pl.Schema, wanted: str) -> str:
    chosen = wanted
    while chosen in schema:
        chosen = "_" + chosen
    return chosen


def literal(value: object) -> Expr:
    match value:
        case datetime():
            return raw(value.isoformat(sep=" "))
        case date() | time():
            return raw(value.isoformat())
    return raw(value)


def condition(row: dict[str, object], schema: pl.Schema) -> Expr:
    field = str(row.get("field", "")).strip()
    if field not in schema:
        raise EngineError("missing_column", column=field)
    operator = BY_KEY.get(str(row.get("operator", "")))
    if operator is None:
        raise EngineError("unknown_operator", operator=str(row.get("operator", "")))
    dtype = schema[field]
    kind = family(dtype)
    if kind not in operator.families:
        raise EngineError("operator_not_for_type", operator=operator.label, field=field, kind=kind.value)
    value_kind = operator.value_family or kind
    values: list[object] = []
    if operator.arity is Arity.LIST:
        values = [parse(item, dtype, value_kind, field) for item in row.get("values") or []]
    elif operator.arity is not Arity.NONE:
        for key in ("value", "value2") if operator.arity is Arity.TWO else ("value",):
            found = row.get(key)
            if found is None or (str(found) == "" and value_kind is not Family.TEXT):
                raise EngineError("missing_value", field=field)
            values.append(parse(found, dtype, value_kind, field))
    column = col(field)
    given = [literal(value) for value in values]
    match operator.key:
        case "equals":
            return binary("==", column, given[0])
        case "not_equals":
            return either([column.method("isNull"), binary("!=", column, given[0])])
        case "one_of" | "not_one_of":
            present = [literal(value).doc for value in values if value is not None]
            matched = column.method("isin", *present) if present else raw(False)
            if operator.key == "one_of":
                return either([matched, column.method("isNull")]) if None in values else matched
            if None in values:
                return every([column.method("isNotNull"), invert(matched)])
            return either([column.method("isNull"), invert(matched)])
        case "begins_with" | "ends_with" | "contains" | "not_begins_with" | "not_ends_with" | "not_contains":
            name = {"begins_with": "startswith", "ends_with": "endswith", "contains": "contains"}[operator.key.removeprefix("not_")]
            test = column.method(name, given[0].doc)
            return either([column.method("isNull"), invert(test)]) if operator.negative else test
        case "greater":
            return binary(">", column, given[0])
        case "greater_equal":
            return binary(">=", column, given[0])
        case "less":
            return binary("<", column, given[0])
        case "less_equal":
            return binary("<=", column, given[0])
        case "between":
            return column.method("between", given[0].doc, given[1].doc)
        case "in_last_days":
            today = f("current_date")
            day = column if dtype == pl.Date else f("to_date", column)
            return day.method("between", f("date_sub", today, py(int(values[0]))).doc, today.doc)
        case "is_true":
            return column
        case "is_false":
            return invert(column)
        case "is_empty":
            return either([column.method("isNull"), binary("==", column, raw(""))])
        case "is_not_empty":
            return every([column.method("isNotNull"), binary("!=", column, raw(""))])
        case "is_null":
            return column.method("isNull")
        case "is_not_null":
            return column.method("isNotNull")
    raise EngineError("unknown_operator", operator=operator.key)


def conditions(rows: list[dict[str, object]], schema: pl.Schema) -> Expr:
    groups: list[list[Expr]] = [[]]
    for row in rows:
        if not str(row.get("field", "")).strip():
            continue
        if row.get("join") == OR and groups[-1]:
            groups.append([])
        groups[-1].append(condition(row, schema))
    filled = [group for group in groups if group]
    if not filled:
        raise EngineError("missing_setting", setting="Keep rows where")
    return either([every(group) for group in filled])


def split_outputs(step: Step, frame: str, keep: Expr, first: str, second: str, after: list[Doc], made: Statement | None) -> None:
    tail = after
    if step.wants(first) and step.wants(second):
        if made is None:
            step.shared.uses[frame] = step.shared.uses.get(frame, 0) + 1
        else:
            made.cache = True
        name = step.local("keep")
        step.code.assign(name, keep.doc)
        kept = code(name)
        step.set(first, chain(frame, method("filter", kept.doc), *tail))
        step.set(second, chain(frame, method("filter", either([invert(kept), kept.method("isNull")]).doc), *tail))
    elif step.wants(first):
        step.set(first, chain(frame, method("filter", keep.doc), *tail))
    else:
        step.set(second, chain(frame, method("filter", either([invert(keep), keep.method("isNull")]).doc), *tail))


def filter_rows(step: Step) -> None:
    schema = step.schema("in")
    if step.config["mode"] == EXPRESSION:
        keep = translate(step.require("expression"), schema)
    else:
        keep = conditions(list(step.config["conditions"]), schema)
    split_outputs(step, step.frame("in"), keep, "true", "false", [], None)


NATURAL = "lambda part: F.when(part.rlike(r\"^\\d\"), F.lpad(part, 20, \"0\")).otherwise(part)"


def sort_key(name: str, dtype: pl.DataType, text: str, descending: bool, last: bool) -> Doc:
    suffix = ("desc" if descending else "asc") + ("_nulls_last" if last else "_nulls_first")
    if not is_text(dtype) or text == sort_tool.CASE_SENSITIVE:
        return call("F." + suffix, ref(name))
    key = col(name)
    if text in (sort_tool.IGNORE_CASE, sort_tool.NATURAL_IGNORE_CASE):
        key = f("lower", key)
    if text in (sort_tool.NATURAL, sort_tool.NATURAL_IGNORE_CASE):
        parts = f("regexp_extract_all", key, f("lit", py(sort_tool.PARTS)), "0")
        key = f("array_join", f("transform", parts, NATURAL), py(""))
    return key.method(suffix).doc


def sort_rows(step: Step) -> None:
    schema = step.schema("in")
    rows = [row for row in step.config["fields"] if str(row.get("field", "")).strip()]
    if not rows:
        raise EngineError("missing_setting", setting="Sort by")
    default_last = bool(step.config["nulls_last"])
    keys: list[Doc] = []
    for row in rows:
        name = str(row["field"]).strip()
        fields_of(schema, [name])
        chosen = row.get("nulls", sort_tool.DEFAULT)
        last = default_last if chosen == sort_tool.DEFAULT else chosen == sort_tool.LAST
        keys.append(sort_key(name, schema[name], str(row.get("text", sort_tool.CASE_SENSITIVE)), row.get("order") == sort_tool.DESCENDING, last))
    step.set("out", chain(step.frame("in"), method("orderBy", *keys)))


def keep_rows(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    mode = str(config["mode"])
    n = int(config["n"])
    if n < 0:
        raise EngineError("out_of_range", setting="N", minimum=0)
    groups = fields_of(schema, names(config["group_by"]))
    percent = mode == sample_tool.RANDOM_PERCENT or (mode in sample_tool.COUNTED and config["unit"] == sample_tool.PERCENT)
    frame = step.frame("in")
    if mode == sample_tool.FIRST and not groups and not percent and not step.wants("rest"):
        step.set("out", chain(frame, method("limit", str(n))))
        return
    step.need(WINDOW)
    row = fresh(schema, "_row")
    position = fresh(schema, "_position")
    size = fresh(schema, "_size")
    helpers = [row, position]
    ops: list[Doc] = [method("withColumn", py(row), "F.monotonically_increasing_id()")]
    by_group = call("Window.partitionBy", *(ref(name) for name in groups))
    ordering: Doc = call("F.row_number")
    match mode:
        case sample_tool.LARGEST | sample_tool.SMALLEST:
            field = step.require("field")
            fields_of(schema, [field])
            ranking = "F.rank" if bool(config["ties"]) else "F.row_number"
            key = col(field).method("desc_nulls_last" if mode == sample_tool.LARGEST else "asc_nulls_last")
            over = join(by_group, method("orderBy", key.doc, py(row)))
            ops.append(method("withColumn", py(position), join(ranking, "().over(", over, ") - 1")))
        case sample_tool.RANDOM | sample_tool.RANDOM_PERCENT:
            over = join(by_group, method("orderBy", call("F.rand", str(int(config["seed"])))))
            ops.append(method("withColumn", py(position), join(ordering, ".over(", over, ") - 1")))
        case _:
            over = join(by_group, method("orderBy", py(row)))
            ops.append(method("withColumn", py(position), join(ordering, ".over(", over, ") - 1")))
    sized = percent or mode in (sample_tool.LAST, sample_tool.SKIP_LAST)
    if sized:
        helpers.append(size)
        ops.append(method("withColumn", py(size), join('F.count("*").over(', by_group, ")")))
    at = col(position)
    count: Expr = raw(n)
    if percent:
        count = f("ceil", binary("/", binary("*", col(size), raw(n)), raw(100)))
    offset = int(config["offset"]) - 1
    shifted = binary("-", at, raw(offset)) if offset else at
    match mode:
        case sample_tool.LAST:
            keep = binary(">=", at, binary("-", col(size), count))
        case sample_tool.SKIP:
            keep = binary(">=", at, count)
        case sample_tool.SKIP_LAST:
            keep = binary("<", at, binary("-", col(size), count))
        case sample_tool.RANGE:
            keep = every([binary(">=", at, raw(offset)), binary("<", at, raw(offset + n))])
        case sample_tool.EVERY:
            if n < 1:
                raise EngineError("out_of_range", setting="N", minimum=1)
            keep = binary("==", binary("%", shifted, raw(n)), raw(0))
            keep = every([binary(">=", at, raw(offset)), keep]) if offset else keep
        case sample_tool.ALTERNATE:
            if n < 1:
                raise EngineError("out_of_range", setting="N", minimum=1)
            keep = binary("<", binary("%", shifted, raw(n + int(config["skip"]))), raw(n))
            keep = every([binary(">=", at, raw(offset)), keep]) if offset else keep
        case sample_tool.LARGEST | sample_tool.SMALLEST:
            keep = every([col(str(config["field"])).method("isNotNull"), binary("<", at, count)])
        case _:
            keep = binary("<", at, count)
    numbered = step.local("numbered")
    made = step.code.assign(numbered, chain(frame, *ops))
    split_outputs(step, numbered, keep, "out", "rest", [method("drop", *(py(name) for name in helpers))], made)


def unique_key(name: str, dtype: pl.DataType, trim: bool, ignore_case: bool) -> Doc:
    if not is_text(dtype) or not (trim or ignore_case):
        return Text(ref(name))
    key = col(name)
    if trim:
        key = f("trim", key)
    if ignore_case:
        key = f("lower", key)
    return key.doc


def remove_duplicates(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    fields = fields_of(schema, names(config["fields"]) or schema.names())
    trim = bool(config["trim"])
    ignore_case = bool(config["ignore_case"])
    keep = str(config["keep"])
    frame = step.frame("in")
    plain = not (trim or ignore_case) and fields == schema.names()
    if plain and keep == unique_tool.FIRST and not step.wants("duplicates"):
        step.set("unique", chain(frame, method("dropDuplicates")))
        return
    step.need(WINDOW)
    row = fresh(schema, "_row")
    counted = fresh(schema, "_count")
    by_key = call("Window.partitionBy", *(unique_key(name, schema[name], trim, ignore_case) for name in fields))
    ops: list[Doc] = []
    if keep == unique_tool.ONLY:
        ops.append(method("withColumn", py(counted), join('F.count("*").over(', by_key, ")")))
        kept = binary("==", col(counted), raw(1))
        helpers = [counted]
    else:
        order = py(row) if keep == unique_tool.FIRST else col(row).method("desc").doc
        ops.append(method("withColumn", py(row), "F.monotonically_increasing_id()"))
        ops.append(method("withColumn", py(counted), join("F.row_number().over(", by_key, method("orderBy", order), ")")))
        kept = binary("==", col(counted), raw(1))
        helpers = [row, counted]
    numbered = step.local("numbered")
    made = step.code.assign(numbered, chain(frame, *ops))
    split_outputs(step, numbered, kept, "unique", "duplicates", [method("drop", *(py(name) for name in helpers))], made)


ROW_EMITTERS = {"filter": filter_rows, "sort": sort_rows, "sample": keep_rows, "unique": remove_duplicates}
