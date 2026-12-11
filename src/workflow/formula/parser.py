# docs/formula/parser.md
from dataclasses import dataclass

from workflow.engine.messages import EngineError
from workflow.formula.lexer import Token, TokenKind, tokenize


@dataclass(frozen=True, slots=True)
class Literal:
    value: object


@dataclass(frozen=True, slots=True)
class FieldRef:
    name: str
    position: int


@dataclass(frozen=True, slots=True)
class Unary:
    operator: str
    operand: "Expression"


@dataclass(frozen=True, slots=True)
class Binary:
    operator: str
    left: "Expression"
    right: "Expression"


@dataclass(frozen=True, slots=True)
class Call:
    name: str
    arguments: tuple["Expression", ...]
    position: int


@dataclass(frozen=True, slots=True)
class Conditional:
    branches: tuple[tuple["Expression", "Expression"], ...]
    otherwise: "Expression | None"


Expression = Literal | FieldRef | Unary | Binary | Call | Conditional

BINARY: dict[str, tuple[int, str]] = {
    "or": (1, "or"),
    "||": (1, "or"),
    "and": (2, "and"),
    "&&": (2, "and"),
    "=": (4, "eq"),
    "==": (4, "eq"),
    "!=": (4, "ne"),
    "<>": (4, "ne"),
    "<": (4, "lt"),
    "<=": (4, "le"),
    ">": (4, "gt"),
    ">=": (4, "ge"),
    "+": (5, "add"),
    "-": (5, "sub"),
    "*": (6, "mul"),
    "/": (6, "div"),
    "%": (6, "mod"),
}

NOT_POWER = 3
SIGN_POWER = 7

KEYWORDS: frozenset[str] = frozenset(
    {"if", "then", "elseif", "else", "endif", "and", "or", "not", "true", "false", "null"}
)


class Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.index = 0

    def peek(self) -> Token:
        return self.tokens[self.index]

    def advance(self) -> Token:
        token = self.tokens[self.index]
        if token.kind is not TokenKind.END:
            self.index += 1
        return token

    def word(self, token: Token) -> str:
        if token.kind is TokenKind.NAME and token.text.lower() in KEYWORDS:
            return token.text.lower()
        return ""

    def unexpected(self, token: Token) -> EngineError:
        if token.kind is TokenKind.END:
            return EngineError("formula_unexpected_end")
        return EngineError("formula_unexpected", token=token.text, position=token.position)

    def expect(self, kind: TokenKind) -> Token:
        token = self.advance()
        if token.kind is not kind:
            raise self.unexpected(token)
        return token

    def expect_word(self, word: str) -> None:
        token = self.advance()
        if self.word(token) != word:
            raise self.unexpected(token)

    def binary(self, token: Token) -> str:
        if token.kind is TokenKind.OPERATOR and token.text in BINARY:
            return token.text
        word = self.word(token)
        if word in ("and", "or"):
            return word
        return ""

    def expression(self, power: int = 0) -> Expression:
        left = self.prefix()
        while True:
            operator = self.binary(self.peek())
            if not operator:
                return left
            bind, name = BINARY[operator]
            if bind <= power:
                return left
            self.advance()
            left = Binary(name, left, self.expression(bind))

    def prefix(self) -> Expression:
        token = self.advance()
        match token.kind:
            case TokenKind.NUMBER | TokenKind.STRING:
                return Literal(token.value)
            case TokenKind.FIELD:
                return FieldRef(token.text, token.position)
            case TokenKind.OPEN:
                inner = self.expression()
                self.expect(TokenKind.CLOSE)
                return inner
            case TokenKind.OPERATOR if token.text == "-":
                return Unary("neg", self.expression(SIGN_POWER))
            case TokenKind.OPERATOR if token.text == "+":
                return self.expression(SIGN_POWER)
            case TokenKind.OPERATOR if token.text == "!":
                return Unary("not", self.expression(NOT_POWER))
            case TokenKind.NAME:
                return self.name(token)
        raise self.unexpected(token)

    def name(self, token: Token) -> Expression:
        match self.word(token):
            case "not":
                return Unary("not", self.expression(NOT_POWER))
            case "true":
                return Literal(True)
            case "false":
                return Literal(False)
            case "null":
                return Literal(None)
            case "if":
                return self.conditional()
            case "":
                if self.peek().kind is TokenKind.OPEN:
                    return self.call(token)
                raise EngineError("formula_unknown_name", name=token.text, position=token.position)
        raise self.unexpected(token)

    def call(self, token: Token) -> Expression:
        self.expect(TokenKind.OPEN)
        arguments: list[Expression] = []
        if self.peek().kind is TokenKind.CLOSE:
            self.advance()
            return Call(token.text, (), token.position)
        while True:
            arguments.append(self.expression())
            separator = self.advance()
            if separator.kind is TokenKind.CLOSE:
                return Call(token.text, tuple(arguments), token.position)
            if separator.kind is not TokenKind.COMMA:
                raise self.unexpected(separator)

    def conditional(self) -> Expression:
        branches: list[tuple[Expression, Expression]] = []
        condition = self.expression()
        self.expect_word("then")
        branches.append((condition, self.expression()))
        while True:
            token = self.advance()
            match self.word(token):
                case "elseif":
                    condition = self.expression()
                    self.expect_word("then")
                    branches.append((condition, self.expression()))
                case "else":
                    otherwise = self.expression()
                    self.expect_word("endif")
                    return Conditional(tuple(branches), otherwise)
                case "endif":
                    return Conditional(tuple(branches), None)
                case _:
                    raise self.unexpected(token)


def parse(source: str) -> Expression:
    tokens = tokenize(source)
    if tokens[0].kind is TokenKind.END:
        raise EngineError("formula_empty")
    parser = Parser(tokens)
    tree = parser.expression()
    trailing = parser.peek()
    if trailing.kind is not TokenKind.END:
        raise parser.unexpected(trailing)
    return tree
