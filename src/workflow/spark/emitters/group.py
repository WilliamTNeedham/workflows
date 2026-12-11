# docs/spark/emitters.md
import polars as pl

from workflow.spark.code import Doc, Part, Text, call, chain, items, join, mapping, method, py
from workflow.spark.emitters.clean import typed_literal
from workflow.spark.emitters.common import AFTER, BEFORE, WINDOW, frame_of, names, per_field, window, with_columns
from workflow.spark.emitters.rows import fresh
from workflow.spark.expr import Expr, binary, code, col, f, lit, raw, ref, when
from workflow.spark.notebook import Step
from workflow.spark.types import spark_type
from workflow.tools import aggregates as measures
from workflow.tools import cross_tab as pivoting
from workflow.tools import running_total as running
from workflow.tools import summarize as summarizing
from workflow.tools import transpose as unpivoting
from workflow.tools import transpose_table as flipping
from workflow.tools import window as windows

SIMPLE: dict[str, str] = {
    "Sum": "sum",
    "Average": "avg",
    "Median": "median",
    "Min": "min",
    "Max": "max",
    "Product": "product",
    "Std Dev": "stddev",
    "Variance": "variance",
    "Std Dev (Population)": "stddev_pop",
    "Variance (Population)": "var_pop",
    "Mode": "mode",
    "Count": "count",
}
ORDERED: frozenset[str] = frozenset(
    {"First", "Last", "First Non-Null", "Last Non-Null", "Longest", "Shortest", measures.CONCATENATE, measures.LIST, measures.DISTINCT_LIST, measures.ALL_ROWS}
)
RUNNING: dict[str, str] = {
    running.SUM: "sum",
    running.COUNT: "count",
    running.AVERAGE: "avg",
    running.MINIMUM: "min",
    running.MAXIMUM: "max",
    running.PRODUCT: "product",
}
MOVING: dict[str, str] = {
    "Moving Average": "avg",
    "Moving Sum": "sum",
    "Moving Min": "min",
    "Moving Max": "max",
    "Moving Median": "median",
    "Moving Std Dev": "stddev",
    windows.COUNT: "count",
}


def in_order(row: str, value: Expr) -> Expr:
    pairs = f("collect_list", f("struct", col(row), value.alias("value")))
    return code(join(f("sort_array", pairs).doc, '["value"]'))


def as_text(value: Expr, dtype: pl.DataType) -> Expr:
    return value if spark_type(dtype) == "string" else value.cast("string")


def measure(action: str, field: str, option: str, schema: pl.Schema, row: str) -> Expr:
    if action == measures.COUNT_ROWS:
        return f("count", lit(1))
    if action == measures.ALL_ROWS:
        return in_order(row, f("struct", *(ref(name) for name in schema.names())))
    value = col(field)
    if action in SIMPLE:
        return f(SIMPLE[action], value)
    match action:
        case "Count Distinct":
            return binary("+", f("count_distinct", value), f("max", value.method("isNull").cast("int")))
        case "Count Null":
            return f("count_if", value.method("isNull"))
        case "First":
            return f("min_by", value, col(row))
        case "Last":
            return f("max_by", value, col(row))
        case "First Non-Null":
            return f("min_by", value, when([(value.method("isNotNull"), col(row))], None))
        case "Last Non-Null":
            return f("max_by", value, when([(value.method("isNotNull"), col(row))], None))
        case "Longest" | "Shortest":
            text = as_text(value, schema[field])
            rank = when([(value.method("isNotNull"), f("struct", f("length", text), col(row)))], None)
            return f("max_by" if action == "Longest" else "min_by", text, rank)
        case measures.CONCATENATE:
            return f("array_join", in_order(row, as_text(value, schema[field])), py(measures.separator(option)))
        case measures.LIST:
            return in_order(row, value)
        case measures.DISTINCT_LIST:
            return f("array_distinct", in_order(row, value))
        case measures.PERCENTILE:
            share = measures.percent(option, field) / 100
            place = f("round", binary("*", binary("-", f("count", value), raw(1)), raw(share))).cast("int")
            return code(join(f("sort_array", f("collect_list", value)).doc, "[", place.doc, "]"))
    weight = col(option.strip())
    return binary("/", f("sum", binary("*", value, weight)), f("sum", when([(value.method("isNotNull"), weight)], None)))


def needs_order(actions: list[str]) -> bool:
    return any(action in ORDERED for action in actions)


def summarize_rows(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    rows = [row for row in config["fields"] if str(row.get("field", "")).strip() or str(row.get("action", measures.GROUP_BY)) in measures.ROW_ACTIONS]
    actions = [str(row.get("action", measures.GROUP_BY)) for row in rows]
    has_keys = measures.GROUP_BY in actions
    appearance = has_keys and config["order"] == summarizing.APPEARANCE
    row = fresh(schema, "_row")
    first = fresh(schema, "_first")
    keys: list[Doc] = []
    key_names: list[str] = []
    values: list[Doc] = []
    for entry, action in zip(rows, actions):
        field = str(entry.get("field", "")).strip()
        option = str(entry.get("option", ""))
        name = str(entry.get("name", "")).strip()
        output = name or (field if action == measures.GROUP_BY else measures.default_name(action, field, option))
        if action == measures.GROUP_BY:
            keys.append(Text(ref(field)) if output == field else col(field).alias(output).doc)
            key_names.append(output)
        else:
            values.append(measure(action, field, option, schema, row).alias(output).doc)
    ops: list[Doc] = []
    if needs_order(actions) or appearance:
        ops.append(method("withColumn", py(row), "F.monotonically_increasing_id()"))
    if not has_keys:
        ops.append(method("agg", *values))
    else:
        if appearance:
            values.append(f("min", col(row)).alias(first).doc)
        ops.append(method("groupBy", *keys))
        ops.append(method("agg", *values))
        if appearance:
            ops.append(method("orderBy", py(first)))
            ops.append(method("drop", py(first)))
        else:
            sort = "asc_nulls_last" if config["order"] == summarizing.ASCENDING else "desc_nulls_last"
            ops.append(method("orderBy", *(call("F." + sort, py(name)) for name in key_names)))
    step.set("out", chain(step.frame("in"), *ops))


def ordering(step: Step, schema: pl.Schema, groups: list[str], order: str, descending: bool, row: str) -> Doc:
    keys: list[Part] = []
    if order:
        keys.append(call("F.desc", ref(order)) if descending else ref(order))
    keys.append(py(row))
    return window(step, groups, *keys)


def running_totals(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    groups = names(config["group_by"])
    order = str(config["order_by"]).strip()
    row = fresh(schema, "_row")
    spec = step.local("rows")
    bounds = AFTER if config["direction"] == running.UP else BEFORE
    step.code.assign(spec, frame_of(ordering(step, schema, groups, order, False, row), bounds))
    carry = config["nulls"] == running.CARRY
    function = RUNNING[str(config["function"])]
    pairs: list[tuple[str, Expr]] = []
    for name in names(config["fields"]):
        total = code(join(f(function, col(name)).doc, method("over", spec)))
        if not carry:
            total = when([(col(name).method("isNotNull"), total)], None)
        pairs.append((str(config["prefix"]) + name + str(config["suffix"]), total))
    ops = [method("withColumn", py(row), "F.monotonically_increasing_id()"), with_columns(pairs), method("drop", py(row))]
    step.set("out", chain(step.frame("in"), *ops))


def moving_bounds(size: int, position: str) -> tuple[str, str]:
    match position:
        case windows.CENTERED:
            return str(-(size // 2)), str(size - 1 - size // 2)
        case windows.LEADING:
            return "Window.currentRow", str(size - 1)
    return str(-(size - 1)), "Window.currentRow"


def window_calculations(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    fields = names(config["fields"])
    groups = names(config["group_by"])
    order = str(config["order_by"]).strip()
    function = str(config["function"])
    prefix = str(config["prefix"])
    suffix = str(config["suffix"]) or ("" if prefix else "_" + windows.SHORT[function])
    descending = config["direction"] == windows.DESCENDING
    row = fresh(schema, "_row")
    frame = step.frame("in")
    pairs: list[tuple[str, Expr]] = []
    if function in windows.GROUPS:
        if groups:
            spec = step.local("groups")
            step.code.assign(spec, window(step, groups))
            totals = {name: code(join(f("sum" if function != windows.GROUP_AVERAGE else "avg", col(name)).doc, method("over", spec))) for name in fields}
        else:
            stats = step.local("stats")
            measured = [f("sum" if function != windows.GROUP_AVERAGE else "avg", col(name)).alias(name).doc for name in fields]
            step.code.assign(stats, chain(frame, method("agg", *measured), method("first")))
            step.frame("in")
            totals = {name: code(call("F.lit", stats + "[" + py(name) + "]")) for name in fields}
        for name in fields:
            value = totals[name]
            if function == windows.PERCENT_OF_TOTAL:
                value = binary("*", binary("/", col(name), value), raw(100))
            pairs.append((prefix + name + suffix, value))
        step.set("out", chain(frame, with_columns(pairs)))
        return
    spec = step.local("rows")
    ordered = ordering(step, schema, groups, order, descending, row)
    if function in MOVING:
        size = int(config["size"])
        step.code.assign(spec, frame_of(ordered, moving_bounds(size, str(config["position"]))))
    else:
        step.code.assign(spec, ordered)
    offset = str(int(config["offset"]))
    for name in fields:
        value = col(name)
        if function in MOVING:
            counted = col(name) if function != windows.COUNT else lit(1)
            result = code(join(f(MOVING[function], value).doc, method("over", spec)))
            if config["full"]:
                enough = binary(">=", code(join(f("count", counted).doc, method("over", spec))), raw(int(config["size"])))
                result = when([(enough, result)], None)
        else:
            before = code(join(call("F.lag", ref(name), offset), method("over", spec)))
            match function:
                case windows.PREVIOUS:
                    result = before
                case windows.NEXT:
                    result = code(join(call("F.lead", ref(name), offset), method("over", spec)))
                case windows.CHANGE:
                    result = binary("-", value, before)
                case _:
                    result = binary("*", binary("-", binary("/", value, before), raw(1)), raw(100))
        pairs.append((prefix + name + suffix, result))
    ops = [method("withColumn", py(row), "F.monotonically_increasing_id()"), with_columns(pairs), method("drop", py(row))]
    step.set("out", chain(frame, *ops))


def pivot_fill(step: Step, headers: list[str], kept: pl.Schema) -> list[Doc]:
    fill = str(step.config["fill"])
    if fill == "" or not headers:
        return []
    dtype = kept[headers[0]]
    value = pl.Series([fill]).cast(dtype)[0]
    if isinstance(value, (bool, int, float, str)):
        return [method("fillna", py(value), subset=items([py(name) for name in headers]))]
    return per_field(headers, lambda name, base: f("coalesce", base, typed_literal(value, dtype)))


def pivot_rows(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    header = step.require("header")
    value = step.require("value")
    groups = names(config["group"])
    method_name = str(config["method"])
    empty = str(config["null_header"]) or pivoting.NULL_HEADER
    prefix = str(config["prefix"])
    kept = step.out_schema("out")
    headers = [name for name in kept.names() if name not in groups]
    values = [name[len(prefix):] for name in headers]
    row = fresh(schema, "_row")
    text = f("coalesce", as_text(col(header), schema[header]), lit(empty))
    ops: list[Doc] = []
    if method_name in ORDERED:
        ops.append(method("withColumn", py(row), "F.monotonically_increasing_id()"))
    ops.append(method("withColumn", py(header), text.doc))
    ops.append(method("groupBy", *(ref(name) for name in groups)))
    ops.append(method("pivot", py(header), items([py(name) for name in values])))
    ops.append(method("agg", measure(method_name, value, str(config["separator"]), schema, row).doc))
    renamed = [(py(old), py(new)) for old, new in zip(values, headers) if old != new]
    if len(renamed) == 1:
        ops.append(method("withColumnRenamed", *renamed[0]))
    elif renamed:
        ops.append(method("withColumnsRenamed", mapping(renamed)))
    ops.extend(pivot_fill(step, headers, kept))
    step.set("out", chain(step.frame("in"), *ops))


def unpivot_rows(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    keys = names(config["keys"])
    data = names(config["data"]) or [name for name in schema.names() if name not in keys]
    name_field = step.require("name_field")
    value_field = step.require("value_field")
    target = spark_type(step.out_schema("out")[value_field])
    columns = [Text(ref(name)) if spark_type(schema[name]) == target else col(name).cast(target).alias(name).doc for name in data]
    ops: list[Doc] = [method("unpivot", items([ref(name) for name in keys]), items(columns), py(name_field), py(value_field))]
    if config["drop_nulls"]:
        ops.append(method("where", col(value_field).method("isNotNull").doc))
    step.set("out", chain(step.frame("in"), *ops))


def transpose_rows(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    header = str(config["header"]).strip()
    prefix = str(config["prefix"]) or flipping.DEFAULT_PREFIX
    name_field = str(config["name_field"]).strip()
    kept = step.out_schema("out")
    data = [name for name in schema.names() if name != header]
    if not data:
        step.set("out", call("spark.createDataFrame", "[]", py("")))
        return
    field = name_field or fresh(schema, "_field")
    titles = [name for name in kept.names() if name != name_field]
    title = fresh(schema, "_title")
    cell = fresh(schema, "_value")
    target = spark_type(kept[titles[0]]) if titles else "string"
    step.need(WINDOW)
    numbered = f("concat", lit(prefix), code("F.row_number().over(Window.orderBy(F.monotonically_increasing_id()))").cast("string"))
    named = f("coalesce", f("nullif", as_text(col(header), schema[header]), lit("")), numbered) if header else numbered
    columns = [Text(ref(name)) if spark_type(schema[name]) == target else col(name).cast(target).alias(name).doc for name in data]
    places = step.local("fields")
    step.code.assign(places, items([py(name) for name in data]))
    ops: list[Doc] = [
        method("withColumn", py(title), named.doc),
        method("unpivot", items([py(title)]), items(columns), py(field), py(cell)),
        method("groupBy", py(field)),
        method("pivot", py(title), items([py(name) for name in titles])),
        method("agg", f("first", col(cell)).doc),
        method("orderBy", f("array_position", code("F.array(*map(F.lit, " + places + "))"), col(field)).doc),
    ]
    if not name_field:
        ops.append(method("drop", py(field)))
    step.set("out", chain(step.frame("in"), *ops))


GROUP_EMITTERS = {
    "summarize": summarize_rows,
    "running_total": running_totals,
    "window": window_calculations,
    "cross_tab": pivot_rows,
    "transpose": unpivot_rows,
    "transpose_table": transpose_rows,
}
