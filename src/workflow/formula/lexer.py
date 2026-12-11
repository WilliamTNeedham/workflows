# docs/formula/lexer.md
from dataclasses import dataclass
from enum import StrEnum

from workflow.engine.messages import EngineError


class TokenKind(StrEnum):
    NUMBER = "number"
    STRING = "string"
    FIELD = "field"
    NAME = "name"
    OPERATOR = "operator"
    OPEN = "("
    CLOSE = ")"
    COMMA = ","
    END = "end"


@dataclass(frozen=True, slots=True)
class Token:
    kind: TokenKind
    text: str
    position: int
    value: object = None


OPERATORS: tuple[str, ...] = ("==", "!=", "<>", "<=", ">=", "&&", "||", "+", "-", "*", "/", "%", "=", "<", ">", "!")

PUNCTUATION: dict[str, TokenKind] = {"(": TokenKind.OPEN, ")": TokenKind.CLOSE, ",": TokenKind.COMMA}


def field_reference(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


def text_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def read_quoted(source: str, start: int, close: str) -> tuple[str, int] | None:
    parts: list[str] = []
    index = start + 1
    while True:
        end = source.find(close, index)
        if end < 0:
            return None
        parts.append(source[index:end])
        if source.startswith(close, end + 1):
            parts.append(close)
            index = end + 2
        else:
            return "".join(parts), end + 1


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    index = 0
    length = len(source)
    while index < length:
        char = source[index]
        if char.isspace():
            index += 1
        elif source.startswith("//", index):
            end = source.find("\n", index)
            index = length if end < 0 else end
        elif char.isdigit() or (char == "." and source[index + 1 : index + 2].isdigit()):
            index = read_number(source, index, tokens)
        elif char in "\"'":
            read = read_quoted(source, index, char)
            if read is None:
                raise EngineError("formula_unterminated_string", position=index)
            text, end = read
            tokens.append(Token(TokenKind.STRING, text, index, text))
            index = end
        elif char == "[":
            read = read_quoted(source, index, "]")
            if read is None:
                raise EngineError("formula_unterminated_field", position=index)
            name, end = read
            tokens.append(Token(TokenKind.FIELD, name, index, name))
            index = end
        elif char.isalpha() or char == "_":
            end = index
            while end < length and (source[end].isalnum() or source[end] == "_"):
                end += 1
            tokens.append(Token(TokenKind.NAME, source[index:end], index))
            index = end
        elif char in PUNCTUATION:
            tokens.append(Token(PUNCTUATION[char], char, index))
            index += 1
        else:
            operator = next((op for op in OPERATORS if source.startswith(op, index)), None)
            if operator is None:
                raise EngineError("formula_unexpected_character", character=char, position=index)
            tokens.append(Token(TokenKind.OPERATOR, operator, index))
            index += len(operator)
    tokens.append(Token(TokenKind.END, "", length))
    return tokens


def read_number(source: str, start: int, tokens: list[Token]) -> int:
    end = start
    length = len(source)
    while end < length and (source[end].isdigit() or source[end] == "."):
        end += 1
    if end < length and source[end] in "eE":
        exponent = end + 1
        if exponent < length and source[exponent] in "+-":
            exponent += 1
        if exponent < length and source[exponent].isdigit():
            end = exponent
            while end < length and source[end].isdigit():
                end += 1
    text = source[start:end]
    try:
        value: object = int(text) if text.isdigit() else float(text)
    except ValueError as error:
        raise EngineError("formula_bad_number", text=text, position=start) from error
    tokens.append(Token(TokenKind.NUMBER, text, start, value))
    return end
