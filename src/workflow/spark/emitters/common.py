# docs/spark/emitters.md
from collections.abc import Callable

import polars as pl

from workflow.engine.messages import EngineError
from workflow.spark.code import Doc, Part, Text, call, comprehension, items, join, mapping, method, py
from workflow.spark.expr import Expr, code, col, ref
from workflow.spark.notebook import Step
from workflow.spark.types import spark_type

WINDOW = "from pyspark.sql import Window"
LAKEHOUSE = "/lakehouse/default/"
STEP = "    "
NAME = code("F.col(name)")
BEFORE = ("Window.unboundedPreceding", "Window.currentRow")
AFTER = ("Window.currentRow", "Window.unboundedFollowing")


def names(values: object) -> list[str]:
    return [str(value) for value in values] if isinstance(values, list) else []


def texts(fields: list[str]) -> Doc:
    return items([py(name) for name in fields])


def fields_of(schema: pl.Schema, chosen: list[str]) -> list[str]:
    missing = [name for name in chosen if name not in schema]
    if missing:
        raise EngineError("missing_column", column=missing[0])
    return chosen


def with_columns(pairs: list[tuple[str, Expr | Doc]]) -> Doc:
    if len(pairs) == 1:
        name, value = pairs[0]
        return method("withColumn", py(name), value.doc if isinstance(value, Expr) else value)
    return method("withColumns", mapping([(py(name), value.doc if isinstance(value, Expr) else value) for name, value in pairs]))


def per_field(fields: list[str], build: Callable[[str, Expr], Expr | None]) -> list[Doc]:
    pairs: list[tuple[str, Expr]] = []
    shared: dict[str, tuple[Expr, list[str]]] = {}
    for name in fields:
        template = build(name, NAME)
        if template is None:
            continue
        if ref(name) != py(name):
            pairs.append((name, build(name, col(name)) or col(name)))
            continue
        shared.setdefault(template.doc.flat(), (template, []))[1].append(name)
    ops: list[Doc] = []
    for template, group in shared.values():
        if len(group) == 1:
            pairs.append((group[0], build(group[0], col(group[0])) or col(group[0])))
        else:
            ops.append(method("withColumns", comprehension("{", join("name: ", template.doc), join("for name in ", texts(group)), tail="}")))
    if pairs:
        ops.insert(0, with_columns(pairs))
    return ops


def casts(schema: pl.Schema, chosen: list[str] | None = None) -> list[tuple[str, Expr]]:
    picked = schema.names() if chosen is None else chosen
    return [(name, col(name).cast(spark_type(schema[name]))) for name in picked if spark_type(schema[name]) != "string"]


def window(step: Step, groups: list[str], *order: Part) -> Doc:
    step.need(WINDOW)
    if not groups:
        return call("Window.orderBy", *order) if order else call("Window.partitionBy")
    base = call("Window.partitionBy", *(ref(name) for name in groups))
    return join(base, method("orderBy", *order)) if order else base


def frame_of(spec: Part, bounds: tuple[str, str]) -> Doc:
    return join(spec, method("rowsBetween", *bounds))


def block(step: Step, lines: list[str]) -> None:
    for line in lines:
        step.code.line(Text(line))
    step.code.line(Text(""))


def function(name: str, arguments: str, body: list[str]) -> list[str]:
    return ["def " + name + "(" + arguments + "):", *(STEP + line for line in body)]
