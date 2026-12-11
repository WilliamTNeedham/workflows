# docs/spark/formula.md
import re
from collections.abc import Callable
from dataclasses import dataclass

import polars as pl

from workflow.engine.messages import EngineError
from workflow.formula.compiler import Compiler
from workflow.formula.compiler import Resolve as TypeResolve
from workflow.formula.functions import DIFFERENCE_UNITS, FUNCTIONS, OFFSET_UNITS
from workflow.formula.parser import Binary, Call, Conditional, Expression, FieldRef, Literal, Unary, parse
from workflow.spark.code import call, py
from workflow.spark.expr import Expr, binary, code, col, either, f, invert, lit, negate, raw, when
from workflow.spark.patterns import java
from workflow.spark.types import is_date, is_integer, is_nested, is_text, spark_type

Resolve = Callable[[str], Expr | None]

SYMBOLS: dict[str, str] = {
    "or": "|",
    "and": "&",
    "eq": "==",
    "ne": "!=",
    "lt": "<",
    "le": "<=",
    "gt": ">",
    "ge": ">=",
    "sub": "-",
    "mul": "*",
    "div": "/",
}
TRUNC_UNITS: dict[str, str] = {"y": "year", "mo": "month", "w": "week", "d": "day", "h": "hour", "m": "minute", "s": "second"}
DATE_TRUNC_UNITS: frozenset[str] = frozenset({"y", "mo", "w"})
INTERVAL_FIELDS: dict[str, str] = {"y": "years", "mo": "months", "w": "weeks", "d": "days", "h": "hours", "m": "mins", "s": "secs"}
SECONDS: dict[str, int] = {"weeks": 604_800, "days": 86_400, "hours": 3_600, "minutes": 60, "seconds": 1}
MICROSECONDS: dict[str, int] = {"days": 86_400_000_000, "hours": 3_600_000_000, "minutes": 60_000_000, "seconds": 1_000_000}
CONTROL = "[\\x00-\\x1f\\x7f]"
TRUE_WORDS = ("true", "yes", "1", "1.0")
FALSE_WORDS = ("false", "no", "0", "0.0")
REGEX_SPECIAL = re.compile(r"([\\^$.|?*+()\[\]{}])")


def regex_literal(text: str) -> str:
    return REGEX_SPECIAL.sub(r"\\\1", text)


@dataclass(frozen=True, slots=True)
class Arg:
    expr: Expr
    dtype: pl.DataType
    function: str
    index: int

    def value(self) -> object:
        if not self.expr.literal:
            raise EngineError("formula_literal_required", function=self.function, argument=self.index + 1)
        return self.expr.value

    def integer(self) -> int:
        found = self.value()
        try:
            return int(found)
        except (TypeError, ValueError):
            raise EngineError("formula_whole_number_required", function=self.function, argument=self.index + 1) from None

    def text(self) -> str:
        return str(self.value())

    def string(self) -> Expr:
        if is_text(self.dtype) or self.expr.literal:
            return self.expr
        return self.expr.cast("string")

    def timestamp(self) -> Expr:
        return f("to_timestamp", self.expr) if is_date(self.dtype) else self.expr


Translate = Callable[[list[Arg]], Expr]


def unit_code(argument: Arg) -> str:
    name = argument.text().lower()
    found = OFFSET_UNITS.get(name) or OFFSET_UNITS.get(name + "s")
    if found is None:
        raise EngineError("formula_unknown_unit", unit=argument.text())
    return found


def difference_unit(argument: Arg) -> str:
    name = argument.text().lower()
    found = name if name in DIFFERENCE_UNITS else name + "s" if name + "s" in DIFFERENCE_UNITS else None
    if found is None:
        raise EngineError("formula_unknown_unit", unit=argument.text())
    return found


def fixed(value: object) -> str:
    return py(value)


def scaled(argument: Arg, factor: int) -> Expr:
    if factor == 1:
        return argument.expr
    if argument.expr.literal:
        return raw(argument.integer() * factor)
    return binary("*", argument.expr, raw(factor))


def interval(field: str, amount: Expr) -> Expr:
    return code(call("F.make_interval", **{field: amount.column().doc}))


def contains(a: list[Arg]) -> Expr:
    if len(a) > 2 and a[2].value():
        return f("lower", a[0].expr).method("contains", f("lower", a[1].expr).doc)
    return a[0].expr.method("contains", a[1].expr.doc)


def left(a: list[Arg]) -> Expr:
    text = a[0].expr
    if a[1].expr.literal:
        count = a[1].integer()
        if count >= 0:
            return f("substring", text, fixed(1), fixed(count))
        return text.method("substr", lit(1).doc, binary("-", f("length", text), raw(-count)).doc)
    return text.method("substr", lit(1).doc, a[1].expr.column().doc)


def right(a: list[Arg]) -> Expr:
    text = a[0].expr
    if a[1].expr.literal:
        count = a[1].integer()
        if count > 0:
            return f("substring", text, fixed(-count), fixed(count))
        if count == 0:
            return lit("")
        return text.method("substr", lit(1 - count).doc, f("length", text).doc)
    start = binary("+", binary("-", f("length", text), a[1].expr), raw(1))
    return text.method("substr", start.doc, a[1].expr.column().doc)


def substring(a: list[Arg]) -> Expr:
    text = a[0].expr
    if a[1].expr.literal and (len(a) < 3 or a[2].expr.literal):
        offset = a[1].integer()
        start = offset + 1 if offset >= 0 else offset
        if len(a) > 2:
            return f("substring", text, fixed(start), fixed(a[2].integer()))
        return text.method("substr", lit(start).doc, f("length", text).doc)
    start = binary("+", a[1].expr, raw(1))
    length = a[2].expr if len(a) > 2 else f("length", text)
    return text.method("substr", start.column().doc, length.column().doc)


def find(a: list[Arg]) -> Expr:
    if a[1].expr.literal:
        found = f("instr", a[0].expr, py(a[1].text()))
    else:
        found = f("position", a[1].expr, a[0].expr)
    return f("coalesce", binary("-", found, raw(1)), lit(-1))


def pad(at_start: bool) -> Translate:
    def translate(a: list[Arg]) -> Expr:
        text = a[0].string()
        width = a[1].integer()
        filler = (a[2].text() if len(a) > 2 else " ")[:1] or " "
        padded = f("lpad" if at_start else "rpad", text, fixed(width), py(filler))
        return when([(binary("<", f("length", text), raw(width)), padded)], text)

    return translate


def text_before(text: Expr, delimiter: Expr) -> Expr:
    found = text.method("contains", delimiter.doc)
    if delimiter.literal:
        return when([(found, f("substring_index", text, py(str(delimiter.value)), fixed(1)))], None)
    return when([(found, f("call_function", py("substring_index"), text, delimiter, lit(1)))], None)


def text_after(text: Expr, delimiter: Expr) -> Expr:
    if delimiter.literal:
        return f("split", text, py(regex_literal(str(delimiter.value))), fixed(2)).index(1)
    place = f("position", delimiter, text)
    rest = text.method("substr", binary("+", place, f("length", delimiter)).doc, f("length", text).doc)
    return when([(binary(">", place, raw(0)), rest)], None)


def split(a: list[Arg]) -> Expr:
    text = a[0].string()
    if a[1].expr.literal:
        return f("split", text, py(regex_literal(a[1].text())))
    return f("call_function", py("split"), text, a[1].expr)


def regex_extract(a: list[Arg]) -> Expr:
    pattern = a[1].text()
    group = a[2].integer() if len(a) > 2 else 0
    return when([(a[0].expr.method("rlike", py(pattern)), f("regexp_extract", a[0].expr, py(pattern), fixed(group)))], None)


def to_boolean(a: list[Arg]) -> Expr:
    lowered = f("lower", f("trim", a[0].string()))
    return when(
        [
            (lowered.method("isin", *(py(word) for word in TRUE_WORDS)), raw(True)),
            (lowered.method("isin", *(py(word) for word in FALSE_WORDS)), raw(False)),
        ],
        None,
    )


def parsed(name: str) -> Translate:
    def translate(a: list[Arg]) -> Expr:
        if len(a) > 1:
            return f(name, a[0].string(), py(java(a[1].text())))
        return f(name, a[0].string())

    return translate


def is_empty(a: list[Arg]) -> Expr:
    if is_text(a[0].dtype):
        return either([a[0].expr.method("isNull"), binary("==", a[0].expr, raw(""))])
    return a[0].expr.method("isNull")


def in_list(a: list[Arg]) -> Expr:
    return a[0].expr.method("isin", *(x.expr.doc for x in a[1:]))


def rounding(name: str) -> Translate:
    def translate(a: list[Arg]) -> Expr:
        if is_integer(a[0].dtype):
            return a[0].expr
        return f(name, a[0].expr).cast(spark_type(a[0].dtype))

    return translate


def signum(a: list[Arg]) -> Expr:
    found = f("signum", a[0].expr)
    return found.cast("bigint") if is_integer(a[0].dtype) else found


def power(a: list[Arg]) -> Expr:
    found = f("pow", a[0].expr, a[1].expr)
    return found.cast("bigint") if is_integer(a[0].dtype) and is_integer(a[1].dtype) else found


def logarithm(a: list[Arg]) -> Expr:
    if len(a) == 1:
        return f("log", a[0].expr)
    if a[1].expr.literal and isinstance(a[1].value(), (int, float)):
        return f("log", py(float(a[1].value())), a[0].expr)
    return f("log", a[1].expr, a[0].expr)


def truncate(a: list[Arg]) -> Expr:
    if is_integer(a[0].dtype):
        return a[0].expr
    value = a[0].expr
    return when([(binary("<", value, raw(0)), f("ceil", value))], f("floor", value)).cast(spark_type(a[0].dtype))


def floored_mod(left: Expr, right: Expr) -> Expr:
    if right.literal and isinstance(right.value, (int, float)) and right.value > 0:
        return f("pmod", left, py(right.value))
    return binary("%", binary("+", binary("%", left, right), right), right)


def extreme(name: str) -> Translate:
    def translate(a: list[Arg]) -> Expr:
        if len(a) == 1:
            return a[0].expr
        return f(name, *(x.expr for x in a))

    return translate


def total(unit: str) -> Translate:
    def translate(a: list[Arg]) -> Expr:
        micros = f("unix_micros", binary("+", f("timestamp_micros", lit(0)), a[0].expr))
        return binary("/", micros, raw(MICROSECONDS[unit]))

    return translate


def month_start(unit: str) -> Translate:
    def translate(a: list[Arg]) -> Expr:
        if is_date(a[0].dtype):
            return f("trunc", a[0].expr, py(unit))
        return f("date_trunc", py(unit), a[0].expr)

    return translate


def month_end(a: list[Arg]) -> Expr:
    value = a[0].expr
    if is_date(a[0].dtype):
        return f("last_day", value)
    return binary("+", value, interval("days", f("datediff", f("last_day", value), value)))


def year_end(a: list[Arg]) -> Expr:
    last = f("make_date", f("year", a[0].expr), lit(12), lit(31))
    return last if is_date(a[0].dtype) else f("to_timestamp", last)


def make_date(a: list[Arg]) -> Expr:
    parts = [x.expr if is_integer(x.dtype) or x.expr.literal else x.expr.cast("int") for x in a]
    return f("make_date", *parts)


def date_add(a: list[Arg]) -> Expr:
    unit = unit_code(a[2])
    value = a[0].expr
    if is_date(a[0].dtype):
        if unit == "d":
            return f("date_add", value, a[1].expr.doc if a[1].expr.literal else a[1].expr)
        if unit == "w":
            amount = scaled(a[1], 7)
            return f("date_add", value, amount.doc if amount.literal else amount)
        if unit in ("mo", "y"):
            amount = scaled(a[1], 12 if unit == "y" else 1)
            return f("add_months", value, amount.doc if amount.literal else amount)
        return f("to_date", binary("+", f("to_timestamp", value), interval(INTERVAL_FIELDS[unit], a[1].expr)))
    return binary("+", value, interval(INTERVAL_FIELDS[unit], a[1].expr))


def date_diff(a: list[Arg]) -> Expr:
    unit = difference_unit(a[2]) if len(a) > 2 else "days"
    if is_date(a[0].dtype) and is_date(a[1].dtype):
        days = f("datediff", a[1].expr, a[0].expr)
        if unit == "days":
            return days
        if unit == "weeks":
            return binary("/", days, raw(7))
        return binary("*", days, raw(SECONDS["days"] // SECONDS[unit]))
    seconds = binary("-", f("unix_seconds", a[1].timestamp()), f("unix_seconds", a[0].timestamp()))
    if unit == "seconds":
        return seconds
    divided = binary("/", seconds, raw(SECONDS[unit]))
    return divided if unit == "weeks" else divided.cast("bigint")


def date_trunc(a: list[Arg]) -> Expr:
    unit = unit_code(a[1])
    if is_date(a[0].dtype):
        if unit in DATE_TRUNC_UNITS:
            return f("trunc", a[0].expr, py(TRUNC_UNITS[unit]))
        return a[0].expr
    return f("date_trunc", py(TRUNC_UNITS[unit]), a[0].expr)


def json_path(a: list[Arg]) -> str:
    path = a[1].text().strip()
    if path.startswith("$"):
        return path
    return "$." + path if path and not path.startswith("[") else "$" + path


def json_encode(a: list[Arg]) -> Expr:
    if is_nested(a[0].dtype):
        return f("to_json", a[0].expr)
    return f("regexp_extract", f("to_json", f("array", a[0].expr)), py("^\\[(.*)\\]$"), fixed(1))


def list_get(a: list[Arg]) -> Expr:
    if a[1].expr.literal:
        position = a[1].integer()
        if position >= 0:
            return a[0].expr.index(position)
        return f("element_at", a[0].expr, fixed(position))
    start = f("element_at", a[0].expr, binary("+", a[1].expr, raw(1)))
    return when([(binary(">=", a[1].expr, raw(0)), start)], f("element_at", a[0].expr, a[1].expr))


def list_join(a: list[Arg]) -> Expr:
    values = a[0].expr
    inner = getattr(a[0].dtype, "inner", pl.String)
    if not is_text(inner):
        values = values.cast("array<string>")
    if a[1].expr.literal:
        return f("array_join", values, py(a[1].text()))
    return f("call_function", py("array_join"), values, a[1].expr)


def zero_for(dtype: pl.DataType) -> str:
    inner = getattr(dtype, "inner", pl.Float64)
    if is_integer(inner):
        return 'F.lit(0).cast("bigint")'
    return "F.lit(0.0)"


def list_sum(a: list[Arg]) -> Expr:
    zero = zero_for(a[0].dtype)
    return f("aggregate", a[0].expr, zero, "lambda total, value: total + F.coalesce(value, " + zero + ")")


def list_mean(a: list[Arg]) -> Expr:
    summed = f("aggregate", a[0].expr, "F.lit(0.0)", "lambda total, value: total + F.coalesce(value, F.lit(0.0))")
    counted = f("size", f("filter", a[0].expr, "lambda value: value.isNotNull()"))
    return binary("/", summed, counted)


def plain(name: str) -> Translate:
    return lambda a: f(name, *(x.expr for x in a))


def formatted(pattern: str) -> Translate:
    return lambda a: f("date_format", a[0].expr, py(pattern))


TRANSLATIONS: dict[str, Translate] = {
    "contains": contains,
    "startswith": lambda a: a[0].expr.method("startswith", a[1].expr.doc),
    "endswith": lambda a: a[0].expr.method("endswith", a[1].expr.doc),
    "left": left,
    "right": right,
    "substring": substring,
    "length": plain("length"),
    "upper": plain("upper"),
    "lower": plain("lower"),
    "title": plain("initcap"),
    "trim": plain("trim"),
    "trimleft": plain("ltrim"),
    "trimright": plain("rtrim"),
    "replace": lambda a: f("replace", a[0].expr, a[1].expr, a[2].expr),
    "find": find,
    "concat": lambda a: f("concat_ws", py(""), *(x.string() for x in a)),
    "padleft": pad(True),
    "padright": pad(False),
    "reverse": plain("reverse"),
    "regexmatch": lambda a: a[0].expr.method("rlike", py("^(?:" + a[1].text() + ")$")),
    "regexcontains": lambda a: a[0].expr.method("rlike", py(a[1].text())) if a[1].expr.literal else f("regexp_like", a[0].expr, a[1].expr),
    "regexreplace": lambda a: f("regexp_replace", a[0].expr, a[1].expr.doc if a[1].expr.literal else a[1].expr, a[2].expr.doc if a[2].expr.literal else a[2].expr),
    "clean": lambda a: f("regexp_replace", a[0].string(), py(CONTROL), py("")),
    "textbefore": lambda a: text_before(a[0].string(), a[1].expr),
    "textafter": lambda a: text_after(a[0].string(), a[1].expr),
    "textbetween": lambda a: text_before(text_after(a[0].string(), a[1].expr), a[2].expr),
    "split": split,
    "countmatches": lambda a: f("regexp_count", a[0].string(), a[1].expr),
    "regexextract": regex_extract,
    "tonumber": lambda a: a[0].expr.column().cast("double"),
    "tointeger": lambda a: a[0].expr.column().cast("bigint"),
    "tostring": lambda a: (f("bround", a[0].expr, fixed(a[1].integer())) if len(a) > 1 else a[0].expr.column()).cast("string"),
    "toboolean": to_boolean,
    "todate": parsed("to_date"),
    "todatetime": parsed("to_timestamp"),
    "isnull": lambda a: a[0].expr.method("isNull"),
    "isempty": is_empty,
    "ifnull": plain("coalesce"),
    "coalesce": plain("coalesce"),
    "null": lambda a: raw(None),
    "iif": lambda a: when([(a[0].expr, a[1].expr)], a[2].expr),
    "in": in_list,
    "between": lambda a: a[0].expr.method("between", a[1].expr.doc, a[2].expr.doc),
    "abs": plain("abs"),
    "round": lambda a: f("bround", a[0].expr, fixed(a[1].integer() if len(a) > 1 else 0)),
    "ceil": rounding("ceil"),
    "floor": rounding("floor"),
    "sqrt": plain("sqrt"),
    "pow": power,
    "ln": plain("log"),
    "log10": plain("log10"),
    "exp": plain("exp"),
    "sign": signum,
    "log": logarithm,
    "pi": lambda a: f("pi"),
    "trunc": truncate,
    "clip": lambda a: f("least", f("greatest", a[0].expr, a[1].expr), a[2].expr),
    "iseven": lambda a: binary("==", binary("%", a[0].expr, raw(2)), raw(0)),
    "isodd": lambda a: binary("!=", binary("%", a[0].expr, raw(2)), raw(0)),
    "mod": lambda a: floored_mod(a[0].expr, a[1].expr),
    "min": extreme("least"),
    "max": extreme("greatest"),
    "now": lambda a: f("current_timestamp"),
    "today": lambda a: f("current_date"),
    "year": plain("year"),
    "month": plain("month"),
    "day": plain("dayofmonth"),
    "hour": plain("hour"),
    "minute": plain("minute"),
    "second": plain("second"),
    "dateonly": plain("to_date"),
    "timeonly": formatted("HH:mm:ss"),
    "totaldays": total("days"),
    "totalhours": total("hours"),
    "totalminutes": total("minutes"),
    "totalseconds": total("seconds"),
    "weekday": lambda a: binary("+", f("weekday", a[0].expr), raw(1)),
    "quarter": plain("quarter"),
    "dayofyear": plain("dayofyear"),
    "weekofyear": plain("weekofyear"),
    "dayname": formatted("EEEE"),
    "monthname": formatted("MMMM"),
    "startofmonth": month_start("month"),
    "endofmonth": month_end,
    "startofyear": month_start("year"),
    "endofyear": year_end,
    "isweekend": lambda a: f("dayofweek", a[0].expr).method("isin", "1", "7"),
    "daysinmonth": lambda a: f("dayofmonth", f("last_day", a[0].expr)),
    "makedate": make_date,
    "dateadd": date_add,
    "datediff": date_diff,
    "datetrunc": date_trunc,
    "dateformat": lambda a: f("date_format", a[0].expr, py(java(a[1].text()))),
    "dateparse": lambda a: f("to_timestamp", a[0].string(), py(java(a[1].text()))),
    "jsonget": lambda a: f("get_json_object", a[0].string(), py(json_path(a))),
    "jsonencode": json_encode,
    "field": lambda a: a[0].expr.method("getField", py(a[1].text())),
    "listlength": plain("array_size"),
    "listget": list_get,
    "listfirst": lambda a: a[0].expr.index(0),
    "listlast": lambda a: f("element_at", a[0].expr, fixed(-1)),
    "listjoin": list_join,
    "listcontains": lambda a: f("array_contains", a[0].expr, a[1].expr.doc if a[1].expr.literal else a[1].expr),
    "listsum": list_sum,
    "listmin": plain("array_min"),
    "listmax": plain("array_max"),
    "listmean": list_mean,
    "listsort": plain("sort_array"),
    "listunique": plain("array_distinct"),
}


class Translator:
    def __init__(self, schema: pl.Schema, resolve: Resolve | None = None, typing: TypeResolve | None = None) -> None:
        self.schema = schema
        self.resolve = resolve
        self.compiler = Compiler(schema.names(), typing)
        self.empty = pl.LazyFrame(schema=schema)

    def dtype(self, node: Expression) -> pl.DataType:
        found = self.empty.select(self.compiler.compile(node).alias("value")).collect_schema()
        return found["value"]

    def translate(self, node: Expression) -> Expr:
        match node:
            case Literal(value):
                return raw(value)
            case FieldRef(name, _):
                resolved = self.resolve(name) if self.resolve is not None else None
                if resolved is not None:
                    return resolved
                self.compiler.compile(node)
                return col(name)
            case Unary("neg", operand):
                return negate(self.translate(operand))
            case Unary(_, operand):
                return invert(self.translate(operand))
            case Binary("add", left, right):
                return self.add(node, left, right)
            case Binary("mod", left, right):
                return floored_mod(self.translate(left), self.translate(right))
            case Binary(name, left, right):
                return binary(SYMBOLS[name], self.translate(left), self.translate(right))
            case Conditional(branches, otherwise):
                pairs = [(self.translate(condition), self.translate(value)) for condition, value in branches]
                return when(pairs, None if otherwise is None else self.translate(otherwise))
            case Call(name, arguments, _):
                return self.call(name, arguments)
        raise TypeError(type(node).__name__)

    def add(self, node: Expression, left: Expression, right: Expression) -> Expr:
        if not is_text(self.dtype(node)):
            return binary("+", self.translate(left), self.translate(right))
        parts: list[Expr] = []
        for side in self.added(node):
            value = self.translate(side)
            parts.append(value if is_text(self.dtype(side)) or value.literal else value.cast("string"))
        return f("concat", *parts)

    def added(self, node: Expression) -> list[Expression]:
        if isinstance(node, Binary) and node.operator == "add" and is_text(self.dtype(node)):
            return self.added(node.left) + self.added(node.right)
        return [node]

    def call(self, name: str, arguments: tuple[Expression, ...]) -> Expr:
        function = FUNCTIONS.get(name.lower())
        if function is None:
            raise EngineError("formula_unknown_function", function=name)
        if not function.minimum <= len(arguments) <= function.maximum:
            raise EngineError(
                "formula_argument_count",
                function=function.name,
                minimum=function.minimum,
                maximum=function.maximum,
                given=len(arguments),
            )
        translated = [Arg(self.translate(argument), self.dtype(argument), function.name, index) for index, argument in enumerate(arguments)]
        return TRANSLATIONS[name.lower()](translated)


def translate(source: str, schema: pl.Schema, resolve: Resolve | None = None, typing: TypeResolve | None = None) -> Expr:
    return Translator(schema, resolve, typing).translate(parse(source))

