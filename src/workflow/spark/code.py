# docs/spark/code.md
import keyword
import re
from dataclasses import dataclass, field

WIDTH = 100
STEP = 4
NOT_WORD = re.compile(r"[^0-9A-Za-z]+")
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


class Doc:
    def flat(self) -> str:
        raise NotImplementedError

    def lead(self) -> int:
        return len(self.flat())

    def render(self, indent: int, start: int, tail: int = 0) -> str:
        return self.flat()

    def item(self, indent: int, tail: int = 0) -> str:
        return self.render(indent, indent, tail)


def fits(start: int, text: str, tail: int) -> bool:
    return start + len(text) + tail <= WIDTH


@dataclass(frozen=True, slots=True)
class Text(Doc):
    text: str

    def flat(self) -> str:
        return self.text


@dataclass(frozen=True, slots=True)
class Join(Doc):
    parts: tuple[Doc, ...]

    def flat(self) -> str:
        return "".join(part.flat() for part in self.parts)

    def lead(self) -> int:
        return sum(self.leads(0))

    def leads(self, first: int) -> list[int]:
        found: list[int] = []
        for part in self.parts[first:]:
            found.append(part.lead())
            if found[-1] < len(part.flat()):
                break
        return found

    def after(self, index: int, tail: int) -> int:
        later = self.leads(index + 1)
        broken = bool(later) and later[-1] < len(self.parts[index + len(later)].flat())
        return sum(later) + (0 if broken else tail)

    def render(self, indent: int, start: int, tail: int = 0) -> str:
        out: list[str] = []
        column = start
        for index, part in enumerate(self.parts):
            text = part.render(indent, column, self.after(index, tail))
            out.append(text)
            column = len(text) - text.rfind("\n") - 1 if "\n" in text else column + len(text)
        return "".join(out)


@dataclass(frozen=True, slots=True)
class Group(Doc):
    head: str
    items: tuple[Doc, ...]
    tail: str

    def flat(self) -> str:
        return self.head + ", ".join(item.flat() for item in self.items) + self.tail

    def lead(self) -> int:
        return len(self.head) if self.items else len(self.flat())

    def render(self, indent: int, start: int, tail: int = 0) -> str:
        flat = self.flat()
        if fits(start, flat, tail) or not self.items:
            return flat
        inner = indent + STEP
        lines = [" " * inner + item.item(inner, 1) + "," for item in self.items]
        return self.head + "\n" + "\n".join(lines) + "\n" + " " * indent + self.tail


@dataclass(frozen=True, slots=True)
class Infix(Doc):
    parts: tuple[Doc, ...]
    symbols: tuple[str, ...]

    def flat(self) -> str:
        out = [self.parts[0].flat()]
        for symbol, part in zip(self.symbols, self.parts[1:]):
            out.append(" " + symbol + " " + part.flat())
        return "".join(out)

    def lead(self) -> int:
        return self.parts[0].lead()

    def render(self, indent: int, start: int, tail: int = 0) -> str:
        flat = self.flat()
        if fits(start, flat, tail):
            return flat
        last = len(self.parts) - 1
        lines = [self.parts[0].render(indent, start)]
        for index, (symbol, part) in enumerate(zip(self.symbols, self.parts[1:]), 1):
            lead = symbol + " "
            lines.append(" " * indent + lead + part.render(indent, indent + len(lead), tail if index == last else 0))
        return "\n".join(lines)


@dataclass(frozen=True, slots=True)
class Parens(Doc):
    inner: Doc
    open: str = "("
    close: str = ")"

    def flat(self) -> str:
        return self.open + self.inner.flat() + self.close

    def lead(self) -> int:
        return len(self.open)

    def render(self, indent: int, start: int, tail: int = 0) -> str:
        flat = self.flat()
        if fits(start, flat, tail):
            return flat
        inner = indent + STEP
        return self.open + "\n" + " " * inner + self.inner.item(inner) + "\n" + " " * indent + self.close


@dataclass(frozen=True, slots=True)
class Comprehension(Doc):
    head: str
    body: Doc
    clauses: tuple[Doc, ...]
    tail: str

    def flat(self) -> str:
        return self.head + self.body.flat() + "".join(" " + clause.flat() for clause in self.clauses) + self.tail

    def lead(self) -> int:
        return len(self.head)

    def render(self, indent: int, start: int, tail: int = 0) -> str:
        flat = self.flat()
        if fits(start, flat, tail):
            return flat
        inner = indent + STEP
        lines = [" " * inner + self.body.item(inner)]
        lines.extend(" " * inner + clause.item(inner) for clause in self.clauses)
        return self.head + "\n" + "\n".join(lines) + "\n" + " " * indent + self.tail


@dataclass(frozen=True, slots=True)
class Chain(Doc):
    base: Doc
    ops: tuple[Doc, ...]
    loose: bool = False

    def flat(self) -> str:
        return self.base.flat() + "".join(op.flat() for op in self.ops)

    def lead(self) -> int:
        return 1 if self.ops else self.base.lead()

    def render(self, indent: int, start: int, tail: int = 0) -> str:
        flat = self.flat()
        if (self.loose or len(self.ops) <= 1) and fits(start, flat, tail):
            return flat
        inner = indent + STEP
        lines = [" " * inner + self.base.item(inner)]
        lines.extend(" " * inner + op.item(inner) for op in self.ops)
        return "(\n" + "\n".join(lines) + "\n" + " " * indent + ")"

    def item(self, indent: int, tail: int = 0) -> str:
        flat = self.flat()
        if (self.loose or len(self.ops) <= 1) and fits(indent, flat, tail):
            return flat
        lines = [self.base.item(indent)]
        last = len(self.ops) - 1
        lines.extend(" " * indent + op.item(indent, tail if index == last else 0) for index, op in enumerate(self.ops))
        return "\n".join(lines)

    def then(self, *ops: Doc) -> "Chain":
        return Chain(self.base, self.ops + ops, self.loose)


Part = Doc | str


def doc(value: Part) -> Doc:
    return Text(value) if isinstance(value, str) else value


def join(*parts: Part) -> Doc:
    return Join(tuple(doc(part) for part in parts))


def call(name: str, *arguments: Part, **named: Part) -> Doc:
    items = [doc(argument) for argument in arguments]
    items.extend(join(key + "=", value) for key, value in named.items())
    return Group(name + "(", tuple(items), ")")


def method(name: str, *arguments: Part, **named: Part) -> Doc:
    return call("." + name, *arguments, **named)


def items(values: list[Part]) -> Doc:
    return Group("[", tuple(doc(value) for value in values), "]")


def mapping(pairs: list[tuple[Part, Part]]) -> Doc:
    return Group("{", tuple(join(key, ": ", value) for key, value in pairs), "}")


def comprehension(head: str, body: Part, *clauses: Part, tail: str) -> Doc:
    return Comprehension(head, doc(body), tuple(doc(clause) for clause in clauses), tail)


def chain(base: Part, *ops: Part) -> Chain:
    return Chain(doc(base), tuple(doc(op) for op in ops))


def string(value: str) -> str:
    if "\\" in value and '"' not in value and not value.endswith("\\") and value.isprintable():
        return 'r"' + value + '"'
    found = repr(value)
    if found.startswith("'") and '"' not in value:
        return '"' + found[1:-1].replace("\\'", "'") + '"'
    return found


def py(value: object) -> str:
    match value:
        case str():
            return string(value)
        case list() | tuple():
            return "[" + ", ".join(py(item) for item in value) + "]"
        case dict():
            return "{" + ", ".join(py(key) + ": " + py(item) for key, item in value.items()) + "}"
    return repr(value)


@dataclass(slots=True)
class Statement:
    target: str
    value: Doc
    cache: bool = False

    def render(self) -> str:
        value = self.value
        if self.cache:
            value = value.then(method("cache")) if isinstance(value, Chain) else chain(value, method("cache"))
        if not self.target:
            return value.render(0, 0)
        prefix = self.target + " = "
        if isinstance(value, Infix) and not fits(len(prefix), value.flat(), 0):
            return prefix + "(\n" + " " * STEP + value.item(STEP) + "\n)"
        return prefix + value.render(0, len(prefix))


@dataclass(slots=True)
class Code:
    statements: list[Statement] = field(default_factory=list)

    def assign(self, target: str, value: Part) -> Statement:
        made = Statement(target, doc(value))
        self.statements.append(made)
        return made

    def line(self, value: Part) -> None:
        self.statements.append(Statement("", doc(value)))

    def text(self) -> str:
        return "\n".join(statement.render() for statement in self.statements)


def identifier(text: str, taken: set[str], fallback: str) -> str:
    words = NOT_WORD.sub("_", CAMEL.sub("_", text)).strip("_").lower() or fallback
    if words[0].isdigit() or keyword.iskeyword(words):
        words = fallback + "_" + words
    chosen = words
    number = 2
    while chosen in taken:
        chosen = words + "_" + str(number)
        number += 1
    taken.add(chosen)
    return chosen
