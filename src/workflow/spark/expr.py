# docs/spark/expr.md
from dataclasses import dataclass

from workflow.spark.code import Chain, Doc, Group, Infix, Parens, Part, call, doc, join, method, py

OR = 4
AND = 6
COMPARE = 3
ADD = 8
MULTIPLY = 9
UNARY = 10
ATOM = 12
LEVELS: dict[str, int] = {
    "|": OR,
    "&": AND,
    "==": COMPARE,
    "!=": COMPARE,
    "<": COMPARE,
    "<=": COMPARE,
    ">": COMPARE,
    ">=": COMPARE,
    "+": ADD,
    "-": ADD,
    "*": MULTIPLY,
    "/": MULTIPLY,
    "%": MULTIPLY,
}
MISSING = object()
BY_NAME: frozenset[str] = frozenset({"coalesce", "concat", "struct", "array", "greatest", "least", "arrays_zip", "min_by", "max_by", "nanvl", "nullif"})
NOT_BY_NAME: frozenset[str] = frozenset({"when", "lit", "format_string", "locate", "concat_ws", "call_function", "make_interval", "log", "array_repeat"})

OPPOSITES: dict[str, str] = {"isNull": "isNotNull", "isNotNull": "isNull"}


@dataclass(frozen=True, slots=True)
class Expr:
    doc: Doc
    level: int = ATOM
    value: object = MISSING
    inverse: "Expr | None" = None

    @property
    def literal(self) -> bool:
        return self.value is not MISSING

    def column(self) -> "Expr":
        if self.literal:
            return Expr(call("F.lit", self.doc))
        return self

    def wrapped(self, level: int, strict: bool) -> Doc:
        if self.level < level or (strict and self.level == level):
            return Parens(self.doc)
        return self.doc

    def method(self, name: str, *arguments: Part) -> "Expr":
        target = self.column().wrapped(ATOM, False)
        if name in OPPOSITES and not arguments:
            return Expr(join(target, method(name)), inverse=Expr(join(target, method(OPPOSITES[name]))))
        return Expr(join(target, method(name, *arguments)))

    def cast(self, kind: str) -> "Expr":
        return self.method("cast", py(kind))

    def alias(self, name: str) -> "Expr":
        return self.method("alias", py(name))

    def index(self, position: Part | int) -> "Expr":
        inner = doc(str(position)) if isinstance(position, int) else doc(position)
        return Expr(join(self.column().wrapped(ATOM, False), Parens(inner, "[", "]")))


def raw(value: object) -> Expr:
    return Expr(doc(py(value)), ATOM, value)


def lit(value: object) -> Expr:
    if value is None:
        return Expr(call("F.lit", "None"))
    return Expr(call("F.lit", py(value)))


def ref(name: str) -> str:
    if "." in name or "`" in name:
        return py("`" + name.replace("`", "``") + "`")
    return py(name)


def col(name: str) -> Expr:
    return Expr(call("F.col", ref(name)))


def code(text: Part, level: int = ATOM) -> Expr:
    return Expr(doc(text), level)


def named(argument: Part | Expr, plain: bool) -> Part:
    if not isinstance(argument, Expr):
        return argument
    found = argument.column().doc
    if plain and isinstance(found, Group) and found.head == "F.col(" and len(found.items) == 1:
        return found.items[0]
    return found


def f(name: str, *arguments: Part | Expr) -> Expr:
    every = name in BY_NAME
    first = name not in NOT_BY_NAME
    return Expr(call("F." + name, *(named(argument, every or (first and index == 0)) for index, argument in enumerate(arguments))))


def infix(left: Expr, level: int, first: Doc, symbol: str, second: Doc) -> Doc:
    if left.level == level and first is left.doc and isinstance(first, Infix):
        return Infix(first.parts + (second,), first.symbols + (symbol,))
    return Infix((first, second), (symbol,))


def binary(symbol: str, left: Expr, right: Expr) -> Expr:
    level = LEVELS[symbol]
    if left.literal and right.literal:
        left = left.column()
    if level == OR:
        return Expr(infix(left, level, grouped(left, False), "|", grouped(right, True)), level)
    compare = level == COMPARE
    return Expr(infix(left, level, left.wrapped(level, compare), symbol, right.wrapped(level, True)), level)


def grouped(value: Expr, strict: bool) -> Doc:
    if value.level == AND:
        return Parens(value.doc)
    return value.wrapped(OR, strict)


def every(parts: list[Expr]) -> Expr:
    found = parts[0]
    for part in parts[1:]:
        found = binary("&", found, part)
    return found


def either(parts: list[Expr]) -> Expr:
    found = parts[0]
    for part in parts[1:]:
        found = binary("|", found, part)
    return found


def negate(value: Expr) -> Expr:
    if value.literal and isinstance(value.value, (int, float)) and not isinstance(value.value, bool):
        return raw(-value.value)
    return Expr(join("-", value.column().wrapped(UNARY, False)), UNARY)


def invert(value: Expr) -> Expr:
    if value.literal and isinstance(value.value, bool):
        return raw(not value.value)
    if value.inverse is not None:
        return value.inverse
    return Expr(join("~", value.column().wrapped(UNARY, False)), UNARY)


def when(branches: list[tuple[Expr, Expr]], otherwise: Expr | None) -> Expr:
    condition, value = branches[0]
    ops = [method("when", later.column().doc, result.doc) for later, result in branches[1:]]
    if otherwise is not None and not (otherwise.literal and otherwise.value is None):
        ops.append(method("otherwise", otherwise.doc))
    return Expr(Chain(f("when", condition, value.doc).doc, tuple(ops), True))
