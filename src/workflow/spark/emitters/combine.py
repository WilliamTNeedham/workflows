# docs/spark/emitters.md
import polars as pl

from workflow.spark.code import Doc, Text, call, chain, join, method, py
from workflow.spark.emitters.common import WINDOW, with_columns
from workflow.spark.emitters.rows import fresh
from workflow.spark.expr import Expr, binary, col, every, f, lit, raw, ref, when
from workflow.spark.notebook import Step
from workflow.spark.types import spark_type
from workflow.tools import append_fields as crossing
from workflow.tools import join as joining
from workflow.tools import lookup as looking
from workflow.tools import union as stacking
from workflow.tools.join_keys import chosen, clash_renames, read_pairs, target_type

LEFT = "l"
RIGHT = "r"


def side(alias: str, name: str) -> Expr:
    if not alias:
        return col(name)
    if "." in name or "`" in name:
        name = "`" + name.replace("`", "``") + "`"
    return Expr(call("F.col", py(alias + "." + name)))


def key(alias: str, name: str, dtype: pl.DataType, target: pl.DataType, ignore_case: bool, trim: bool) -> Expr:
    value = side(alias, name)
    if spark_type(dtype) != spark_type(target):
        value = value.cast(spark_type(target))
    if target == pl.String:
        if trim:
            value = f("trim", value)
        if ignore_case:
            value = f("lower", value)
    return value


def condition(pairs: list[tuple[str, str]], first: pl.Schema, second: pl.Schema, ignore_case: bool, trim: bool, nulls: bool) -> Expr:
    parts: list[Expr] = []
    for one, other in pairs:
        target = target_type(first[one], second[other])
        left = key(LEFT, one, first[one], target, ignore_case, trim)
        right = key(RIGHT, other, second[other], target, ignore_case, trim)
        parts.append(left.method("eqNullSafe", right.doc) if nulls else binary("==", left, right))
    return every(parts)


def plain(value: Expr) -> Doc:
    found = value.doc.flat()
    if found.startswith("F.col(") and found.endswith(")") and found.count("(") == 1:
        return Text(found[len("F.col(") : -1])
    return value.doc


def aliased(frame: str, alias: str) -> Doc:
    return chain(frame, method("alias", py(alias)))


def kept(alias: str, names: list[str], renames: dict[str, str]) -> list[Doc]:
    out: list[Doc] = []
    for name in names:
        value = side(alias, name)
        out.append(value.alias(renames[name]).doc if name in renames else value.doc)
    return out


def anti(frame: str, other: str, swapped: Expr, keep: list[str], every_field: bool) -> Doc:
    ops: list[Doc] = [method("alias", py(LEFT)), method("join", chain(other, method("alias", py(RIGHT))), swapped.doc, py("left_anti"))]
    if not every_field:
        ops.append(method("select", *(ref(name) for name in keep)))
    return chain(frame, *ops)


def reuse(step: Step, port: str) -> Doc:
    name = step.out(port)
    step.shared.uses[name] = step.shared.uses.get(name, 0) + 1
    return Text(name)


def join_rows(step: Step) -> None:
    config = step.config
    first, second = step.schema("left"), step.schema("right")
    pairs = read_pairs(config["keys"], "left", "right", "Join on")
    ignore_case, trim, nulls = bool(config["ignore_case"]), bool(config["trim"]), bool(config["nulls_match"])
    left_keep = chosen(config["left_fields"], first.names())
    right_keep = chosen(config["right_fields"], second.names())
    kind = str(config["kind"])
    matched = condition(pairs, first, second, ignore_case, trim, nulls)
    swapped = condition([(b, a) for a, b in pairs], second, first, ignore_case, trim, nulls)
    left_only = lambda: anti(step.frame("left"), step.frame("right"), matched, left_keep, left_keep == first.names())
    right_only = lambda: anti(step.frame("right"), step.frame("left"), swapped, right_keep, right_keep == second.names())
    if step.wants("left"):
        step.set("left", left_only())
    if step.wants("right"):
        step.set("right", right_only())
    if not step.wants("joined"):
        return
    if kind == joining.LEFT_ANTI:
        step.set("joined", reuse(step, "left") if step.wants("left") else left_only())
        return
    if kind == joining.RIGHT_ANTI:
        step.set("joined", reuse(step, "right") if step.wants("right") else right_only())
        return
    indicator = str(config["indicator"]).strip()
    taken = set(left_keep) | ({indicator} if indicator else set())
    renames = clash_renames(taken, right_keep, str(config["prefix"]), str(config["suffix"]))
    left_frame, right_frame = step.frame("left"), step.frame("right")
    marks = (fresh(first, "_left"), fresh(second, "_right")) if indicator else None
    left_ops: list[Doc] = [method("alias", py(LEFT))]
    right_side: Doc = aliased(right_frame, RIGHT)
    if marks is not None:
        left_ops.insert(0, method("withColumn", py(marks[0]), "F.lit(True)"))
        right_side = chain(right_frame, method("withColumn", py(marks[1]), "F.lit(True)"), method("alias", py(RIGHT)))
    values = kept(LEFT, left_keep, {})
    columns = list(right_keep)
    if config["merge_keys"]:
        for one, other in pairs:
            if one in left_keep and other in right_keep:
                pulled = side(RIGHT, other)
                if spark_type(second[other]) != spark_type(first[one]):
                    pulled = pulled.cast(spark_type(first[one]))
                values[left_keep.index(one)] = f("coalesce", side(LEFT, one), pulled).alias(one).doc
                if other in columns:
                    columns.remove(other)
    if values == kept(LEFT, first.names(), {}):
        values = [Text(py(LEFT + ".*"))]
    if columns == second.names() and not renames:
        values.append(Text(py(RIGHT + ".*")))
    else:
        values.extend(kept(RIGHT, columns, renames))
    if marks is not None:
        here, there = side(LEFT, marks[0]).method("isNotNull"), side(RIGHT, marks[1]).method("isNotNull")
        status = when([(every([here, there]), lit(joining.BOTH)), (here, lit(joining.LEFT_ONLY))], lit(joining.RIGHT_ONLY))
        values.append(status.alias(indicator).doc)
    how = joining.HOW[kind]
    step.set("joined", chain(left_frame, *left_ops, method("join", right_side, matched.doc, py(how)), method("select", *values)))


def lookup_rows(step: Step) -> None:
    config = step.config
    own, table = step.schema("in"), step.schema("lookup")
    pairs = read_pairs(config["keys"], "field", "lookup", "Match on")
    ignore_case, trim = bool(config["ignore_case"]), bool(config["trim"])
    keyed = {other for _, other in pairs}
    bring = chosen(config["bring"], table.names()) if config["bring"] else [name for name in table.names() if name not in keyed]
    found = str(config["found"]).strip()
    taken = set(own.names()) | ({found} if found else set())
    renames = clash_renames(taken, bring, str(config["prefix"]), str(config["suffix"]))
    several = str(config["several"])
    lookup = step.frame("lookup")
    right_side: Doc = aliased(lookup, RIGHT)
    if several != looking.ALL:
        rank = fresh(table, "_rank")
        keys = [plain(key("", other, table[other], target_type(own[one], table[other]), ignore_case, trim)) for one, other in pairs]
        order = "F.monotonically_increasing_id()" if several == looking.FIRST else "F.monotonically_increasing_id().desc()"
        step.need(WINDOW)
        spec = step.local("first" if several == looking.FIRST else "last")
        step.code.assign(spec, join(call("Window.partitionBy", *keys), method("orderBy", order)))
        right_side = chain(
            lookup,
            method("withColumn", py(rank), "F.row_number().over(" + spec + ")"),
            method("where", binary("==", col(rank), raw(1)).doc),
            method("alias", py(RIGHT)),
        )
    matched = condition(pairs, own, table, ignore_case, trim, False)
    values = kept(LEFT, own.names(), {}) + kept(RIGHT, bring, renames)
    if found:
        one, other = pairs[0]
        target = target_type(own[one], table[other])
        values.append(key(RIGHT, other, table[other], target, ignore_case, trim).method("isNotNull").alias(found).doc)
    step.set("out", chain(aliased(step.frame("in"), LEFT), method("join", right_side, matched.doc, py("left")), method("select", *values)))


def append_rows(step: Step) -> None:
    config = step.config
    schemas = step.schema_list("in")
    frames = step.frames("in")
    mode = str(config["mode"])
    first = schemas[0].names()
    prepared: list[tuple[list[Doc], list[str]]] = []
    for schema in schemas:
        ops: list[Doc] = []
        names = schema.names()
        if mode == stacking.BY_POSITION and names[: len(first)] != first[: len(names)]:
            renamed = [first[index] if index < len(first) else name for index, name in enumerate(names)]
            ops.append(method("toDF", *(py(name) for name in renamed)))
            names = renamed
        elif mode == stacking.COMMON:
            shared = [name for name in first if all(name in other for other in schemas[1:])]
            if names != shared:
                ops.append(method("select", *(ref(name) for name in shared)))
            names = shared
        prepared.append((ops, names))
    if config["types"] == stacking.TO_TEXT:
        seen: dict[str, str] = {}
        conflicts: list[str] = []
        for schema, (_, names) in zip(schemas, prepared):
            for name in names:
                dtype = spark_type(schema[name]) if name in schema else ""
                if name in seen and seen[name] != dtype and name not in conflicts:
                    conflicts.append(name)
                seen.setdefault(name, dtype)
        for ops, names in prepared:
            cast = [(name, col(name).cast("string")) for name in conflicts if name in names]
            if cast:
                ops.append(with_columns(cast))
    source = str(config["source"]).strip()
    if source:
        labels = [line.strip() for line in str(config["labels"]).splitlines()]
        for index, (ops, _) in enumerate(prepared):
            ops.append(method("withColumn", py(source), lit(stacking.label(labels, index)).doc))
    docs = [chain(frame, *ops) for frame, (ops, _) in zip(frames, prepared)]
    same = all(names == prepared[0][1] for _, names in prepared)
    joins = [method("unionByName", doc) if same else method("unionByName", doc, allowMissingColumns="True") for doc in docs[1:]]
    head = docs[0]
    step.set("out", head.then(*joins) if joins else head)


def cross_join(step: Step) -> None:
    config = step.config
    target, source = step.schema("target"), step.schema("source")
    picked = chosen(config["fields"], source.names())
    prefix = str(config["prefix"])
    suffix = str(config["suffix"]) or ("" if prefix else crossing.DEFAULT_SUFFIX)
    renames = clash_renames(set(target.names()), picked, prefix, suffix)
    ops: list[Doc] = []
    if picked != source.names() or renames:
        ops.append(method("select", *((col(name).alias(renames[name]).doc if name in renames else Text(ref(name))) for name in picked)))
    if config["rows"] == crossing.FIRST_ROW:
        ops.append(method("limit", "1"))
    side = chain(step.frame("source"), *ops)
    hinted = call("F.broadcast", side) if config["rows"] == crossing.FIRST_ROW else side
    step.set("out", chain(step.frame("target"), method("crossJoin", hinted)))


COMBINE_EMITTERS = {
    "join": join_rows,
    "lookup": lookup_rows,
    "union": append_rows,
    "append_fields": cross_join,
}
