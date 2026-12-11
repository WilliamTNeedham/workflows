# docs/tools/conditions.md
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum

import polars as pl

from workflow.engine.messages import EngineError


class Family(StrEnum):
    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    BOOLEAN = "true/false"
    OTHER = "other"


class Arity(StrEnum):
    NONE = "none"
    ONE = "one"
    TWO = "two"
    LIST = "list"


AND = "And"
OR = "Or"
JOINS: tuple[str, ...] = (AND, OR)

EVERY: frozenset[Family] = frozenset(Family)
TEXT_ONLY: frozenset[Family] = frozenset({Family.TEXT})
ORDERED: frozenset[Family] = frozenset({Family.NUMBER, Family.DATE})
DATE_ONLY: frozenset[Family] = frozenset({Family.DATE})
BOOLEAN_ONLY: frozenset[Family] = frozenset({Family.BOOLEAN})

Build = Callable[[pl.Expr, list[object]], pl.Expr]


@dataclass(frozen=True, slots=True)
class Operator:
    key: str
    label: str
    families: frozenset[Family]
    arity: Arity
    build: Build
    negative: bool = False
    date_label: str = ""
    value_family: Family | None = None

    def label_for(self, family: Family) -> str:
        if family is Family.DATE and self.date_label:
            return self.date_label
        return self.label


def one_of(column: pl.Expr, values: list[object]) -> pl.Expr:
    present = [value for value in values if value is not None]
    matched = column.is_in(present) if present else pl.lit(False)
    if len(present) != len(values):
        matched = matched | column.is_null()
    return matched


def in_last_days(column: pl.Expr, values: list[object]) -> pl.Expr:
    today = date.today()
    return column.cast(pl.Date).is_between(today - timedelta(days=int(values[0])), today)


def is_empty(column: pl.Expr, values: list[object]) -> pl.Expr:
    return column.is_null() | (column == "")


OPERATORS: tuple[Operator, ...] = (
    Operator("equals", "equals", EVERY, Arity.ONE, lambda c, v: c == v[0], date_label="is"),
    Operator("not_equals", "does not equal", EVERY, Arity.ONE, lambda c, v: c == v[0], True, "is not"),
    Operator("one_of", "is one of", EVERY, Arity.LIST, one_of),
    Operator("not_one_of", "is not one of", EVERY, Arity.LIST, one_of, True),
    Operator("begins_with", "begins with", TEXT_ONLY, Arity.ONE, lambda c, v: c.str.starts_with(v[0])),
    Operator("not_begins_with", "does not begin with", TEXT_ONLY, Arity.ONE, lambda c, v: c.str.starts_with(v[0]), True),
    Operator("ends_with", "ends with", TEXT_ONLY, Arity.ONE, lambda c, v: c.str.ends_with(v[0])),
    Operator("not_ends_with", "does not end with", TEXT_ONLY, Arity.ONE, lambda c, v: c.str.ends_with(v[0]), True),
    Operator("contains", "contains", TEXT_ONLY, Arity.ONE, lambda c, v: c.str.contains(v[0], literal=True)),
    Operator("not_contains", "does not contain", TEXT_ONLY, Arity.ONE, lambda c, v: c.str.contains(v[0], literal=True), True),
    Operator("greater", "is greater than", ORDERED, Arity.ONE, lambda c, v: c > v[0], date_label="is after"),
    Operator("greater_equal", "is greater than or equal to", ORDERED, Arity.ONE, lambda c, v: c >= v[0], date_label="is on or after"),
    Operator("less", "is less than", ORDERED, Arity.ONE, lambda c, v: c < v[0], date_label="is before"),
    Operator("less_equal", "is less than or equal to", ORDERED, Arity.ONE, lambda c, v: c <= v[0], date_label="is on or before"),
    Operator("between", "is between", ORDERED, Arity.TWO, lambda c, v: c.is_between(v[0], v[1])),
    Operator("in_last_days", "is in the last N days", DATE_ONLY, Arity.ONE, in_last_days, value_family=Family.NUMBER),
    Operator("is_true", "is true", BOOLEAN_ONLY, Arity.NONE, lambda c, v: c == True),
    Operator("is_false", "is false", BOOLEAN_ONLY, Arity.NONE, lambda c, v: c == False),
    Operator("is_empty", "is empty", TEXT_ONLY, Arity.NONE, is_empty),
    Operator("is_not_empty", "is not empty", TEXT_ONLY, Arity.NONE, is_empty, True),
    Operator("is_null", "is null", EVERY, Arity.NONE, lambda c, v: c.is_null()),
    Operator("is_not_null", "is not null", EVERY, Arity.NONE, lambda c, v: c.is_null(), True),
)

BY_KEY: dict[str, Operator] = {operator.key: operator for operator in OPERATORS}

BOOLEAN_WORDS: dict[str, bool] = {"true": True, "yes": True, "1": True, "false": False, "no": False, "0": False}


def family(dtype: pl.DataType) -> Family:
    if dtype == pl.String or dtype == pl.Categorical or dtype == pl.Enum:
        return Family.TEXT
    if dtype.is_numeric():
        return Family.NUMBER
    if dtype == pl.Date or dtype == pl.Datetime or dtype == pl.Time:
        return Family.DATE
    if dtype == pl.Boolean:
        return Family.BOOLEAN
    return Family.OTHER


def operators_for(kind: Family) -> list[Operator]:
    return [operator for operator in OPERATORS if kind in operator.families]


def default_operator(kind: Family) -> str:
    return "is_true" if kind is Family.BOOLEAN else "equals"


def blank_condition(field: str = "", join: str = AND) -> dict[str, object]:
    return {"join": join, "field": field, "operator": "equals", "value": "", "value2": "", "values": []}


def parse(raw: object, dtype: pl.DataType, kind: Family, field: str) -> object:
    if raw is None:
        return None
    text = str(raw)
    cleaned = text.strip()
    try:
        match kind:
            case Family.NUMBER:
                if dtype.is_integer() and cleaned.lstrip("-").isdigit():
                    return int(cleaned)
                return float(cleaned)
            case Family.DATE if dtype == pl.Date:
                return date.fromisoformat(cleaned[:10])
            case Family.DATE if dtype == pl.Time:
                return time.fromisoformat(cleaned)
            case Family.DATE:
                return datetime.fromisoformat(cleaned)
            case Family.BOOLEAN:
                return BOOLEAN_WORDS[cleaned.lower()]
    except (ValueError, KeyError) as error:
        raise EngineError("bad_value", value=text, kind=kind.value, field=field) from error
    return text


def condition(row: dict[str, object], schema: pl.Schema) -> pl.Expr:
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
    match operator.arity:
        case Arity.NONE:
            values: list[object] = []
        case Arity.LIST:
            values = [parse(raw, dtype, value_kind, field) for raw in row.get("values") or []]
        case _:
            keys = ("value", "value2") if operator.arity is Arity.TWO else ("value",)
            values = []
            for key in keys:
                raw = row.get(key)
                if raw is None or (str(raw) == "" and value_kind is not Family.TEXT):
                    raise EngineError("missing_value", field=field)
                values.append(parse(raw, dtype, value_kind, field))
    built = operator.build(pl.col(field), values).fill_null(False)
    return ~built if operator.negative else built


def compile_conditions(rows: list[dict[str, object]], schema: pl.Schema) -> pl.Expr:
    groups: list[list[pl.Expr]] = [[]]
    for row in rows:
        if not str(row.get("field", "")).strip():
            continue
        if row.get("join") == OR and groups[-1]:
            groups.append([])
        groups[-1].append(condition(row, schema))
    filled = [group for group in groups if group]
    if not filled:
        raise EngineError("missing_setting", setting="Keep rows where")
    return pl.any_horizontal([pl.all_horizontal(group) for group in filled])
