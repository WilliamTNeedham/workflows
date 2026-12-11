# docs/spark/emitters.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.spark.code import Doc, Text, chain, join, method, py
from workflow.spark.emitters.columns import type_cast
from workflow.spark.emitters.common import names, with_columns
from workflow.spark.emitters.rows import fresh
from workflow.spark.expr import Expr, binary, col, f, lit, raw, ref
from workflow.spark.notebook import Step
from workflow.spark.types import spark_type
from workflow.tools import json_parse as parsing
from workflow.tools import unnest as nesting

FAIL_FAST = {"mode": "FAILFAST"}
WITH_NULLS = {"ignoreNullFields": "false"}


def member(value: Expr, key: str) -> Expr:
    return Expr(join(value.doc, "[", py(key), "]"))


def expanded(schema: dict[str, pl.DataType], chosen: list[str], keys: list[str], prefix: bool, separator: str, levels: int, fill: bool) -> list[Doc]:
    columns: list[tuple[str, Expr, pl.DataType]] = [(name, col(name), dtype) for name, dtype in schema.items()]
    targets = set(chosen)
    depth = 0
    while targets and (levels == 0 or depth < levels):
        taken = {name for name, _, _ in columns if name not in targets}
        made: list[tuple[str, Expr, pl.DataType]] = []
        created: set[str] = set()
        for name, value, dtype in columns:
            if name not in targets:
                made.append((name, value, dtype))
                continue
            present = {inner.name: inner.dtype for inner in dtype.fields}
            for key in (keys if depth == 0 and keys else list(present)):
                new = name + separator + key if prefix else key
                if new in taken:
                    raise EngineError("duplicate_field", field=new)
                taken.add(new)
                if key in present:
                    made.append((new, member(value, key), present[key]))
                    if isinstance(present[key], pl.Struct):
                        created.add(new)
                elif fill:
                    made.append((new, lit(None), pl.Null()))
                else:
                    raise EngineError("missing_key", field=name, key=key)
        columns = made
        targets = created
        depth += 1
    return [Text(ref(name)) if value.doc == col(name).doc else value.alias(name).doc for name, value, _ in columns]


def parsed(value: Expr, dtype: pl.DataType, strict: bool) -> Expr:
    if isinstance(dtype, (pl.Struct, pl.List, pl.Array)):
        options = [py(FAIL_FAST)] if strict else []
        return f("from_json", value, py(spark_type(dtype)), *options)
    found = f("get_json_object", value, py(parsing.ROOT))
    return found if spark_type(dtype) == "string" else found.cast(spark_type(dtype))


def parse_json(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    field = step.require("field")
    frame = step.frame("in")
    value = col(field)
    if config["mode"] == parsing.EXTRACT:
        pairs: list[tuple[str, Expr]] = []
        for row in config["paths"]:
            if not str(row.get("path", "")).strip():
                continue
            path = parsing.json_path(str(row["path"]), field)
            name = str(row.get("name", "")).strip() or path.removeprefix(parsing.ROOT + ".").removeprefix(parsing.ROOT)
            found, _ = type_cast(f("get_json_object", value, py(path)), str(row.get("type", "")), pl.String())
            pairs.append((name, found))
        ops = [with_columns(pairs)]
        if config["drop_source"]:
            ops.append(method("drop", py(field)))
        step.set("out", chain(frame, *ops))
        return
    lenient = config["invalid"] == parsing.EMPTY
    text = parsing.cleaned(field, lenient)
    dtype = parsing.infer(step.sources["in"][0], text, field, int(config["rows"]))
    if dtype is None:
        step.set("out", Text(frame))
        return
    target = str(config["output"]).strip() or field
    made = method("withColumn", py(target), parsed(value, dtype, not lenient).doc)
    if config["mode"] == parsing.NESTED or not isinstance(dtype, pl.Struct):
        step.set("out", chain(frame, made))
        return
    shape = dict(schema)
    shape[target] = dtype
    columns = expanded(shape, [target], [], bool(config["prefix"]), str(config["separator"]), int(config["levels"]), False)
    step.set("out", chain(frame, made, method("select", *columns)))


def expand_record(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    chosen = names(config["fields"]) or [name for name, dtype in schema.items() if isinstance(dtype, pl.Struct)]
    frame = step.frame("in")
    if not chosen:
        step.set("out", Text(frame))
        return
    keys = [line.strip() for line in str(config["keys"]).splitlines() if line.strip()]
    columns = expanded(dict(schema), chosen, keys, bool(config["prefix"]), str(config["separator"]), int(config["levels"]), config["missing"] == nesting.FILL)
    step.set("out", chain(frame, method("select", *columns)))


def expand_list(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    fields = names(config["fields"])
    keep = bool(config["keep_empty"])
    position = str(config["position"]).strip()
    frame = step.frame("in")
    exploding = "explode_outer" if keep else "explode"
    if len(fields) == 1 and not position:
        step.set("out", chain(frame, method("withColumn", py(fields[0]), f(exploding, col(fields[0])).doc)))
        return
    item = fresh(schema, "_item")
    place = fresh(schema, "_place")
    source = f("arrays_zip", *(col(name) for name in fields)) if len(fields) > 1 else col(fields[0])
    ops: list[Doc] = []
    if position:
        generated = f("pos" + exploding, source).method("alias", py(place), py(item))
        ops.append(method("select", py("*"), generated.doc))
    else:
        ops.append(method("withColumn", py(item), f(exploding, source).doc))
    pairs: list[tuple[str, Expr]] = [(name, member(col(item), name) if len(fields) > 1 else col(item)) for name in fields]
    if position:
        pairs.append((position, binary("+", col(place), raw(1))))
    ops.append(with_columns(pairs))
    ops.append(method("drop", py(item), *([py(place)] if position else [])))
    step.set("out", chain(frame, *ops))


def build_json(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    fields = names(config["fields"]) or schema.names()
    output = step.require("output")
    encoded = f("to_json", f("struct", *(ref(name) for name in fields)), py(WITH_NULLS))
    ops: list[Doc] = [method("withColumn", py(output), encoded.doc)]
    if config["drop"]:
        dropped = [name for name in fields if name != output]
        if dropped:
            ops.append(method("drop", *(py(name) for name in dropped)))
    step.set("out", chain(step.frame("in"), *ops))


JSON_EMITTERS = {
    "json_parse": parse_json,
    "unnest": expand_record,
    "explode": expand_list,
    "json_build": build_json,
}
