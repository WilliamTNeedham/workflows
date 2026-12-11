# docs/tools/text_to_columns.md
import polars as pl

from workflow.engine.datatypes import is_nested
from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.tools.fields import ensure_unique

COLUMNS = "Split to columns"
ROWS = "Split to rows"
KEEP_REST = "Leave extra text in the last column"
DROP_REST = "Drop extra text"
BY_DELIMITER = "By delimiter"
BY_LENGTH = "By number of characters"
BY_POSITIONS = "By positions"
LOWER_TO_UPPER = "Lowercase to uppercase"
UPPER_TO_LOWER = "Uppercase to lowercase"
DIGIT_TO_LETTER = "Digit to non-digit"
LETTER_TO_DIGIT = "Non-digit to digit"
METHODS: tuple[str, ...] = (
    BY_DELIMITER,
    BY_LENGTH,
    BY_POSITIONS,
    LOWER_TO_UPPER,
    UPPER_TO_LOWER,
    DIGIT_TO_LETTER,
    LETTER_TO_DIGIT,
)
EACH = "Each occurrence"
LEFT = "Left-most"
RIGHT = "Right-most"
OCCURRENCES: tuple[str, ...] = (EACH, LEFT, RIGHT)
TRANSITIONS: dict[str, str] = {
    LOWER_TO_UPPER: r"(\p{Ll})(\p{Lu})",
    UPPER_TO_LOWER: r"(\p{Lu})(\p{Ll})",
    DIGIT_TO_LETTER: r"(\d)(\D)",
    LETTER_TO_DIGIT: r"(\D)(\d)",
}
BREAK = "\x1f"
JOIN = "${1}" + BREAK + "${2}"
ESCAPES: dict[str, str] = {"\\t": "\t", "\\n": "\n", "\\r": "\r"}
SPLITTERS: tuple[str, ...] = (BY_DELIMITER, BY_LENGTH)


def split_quoted(text: str, delimiter: str, quote: str, at: str) -> list[str]:
    cuts: list[int] = []
    inside = False
    index = 0
    while index < len(text):
        if text.startswith(quote, index):
            if inside and text.startswith(quote, index + len(quote)):
                index += len(quote)
            else:
                inside = not inside
            index += len(quote)
        elif not inside and text.startswith(delimiter, index):
            cuts.append(index)
            index += len(delimiter)
        else:
            index += 1
    if at == LEFT:
        cuts = cuts[:1]
    elif at == RIGHT:
        cuts = cuts[-1:]
    edges = [(0 - len(delimiter), *cuts), (*cuts, len(text))]
    return [unquoted(text[start + len(delimiter) : end], quote) for start, end in zip(*edges)]


def unquoted(piece: str, quote: str) -> str:
    kept: list[str] = []
    inside = False
    index = 0
    while index < len(piece):
        if piece.startswith(quote, index):
            if inside and piece.startswith(quote, index + len(quote)):
                kept.append(quote)
                index += len(quote)
            else:
                inside = not inside
            index += len(quote)
        else:
            kept.append(piece[index])
            index += 1
    return "".join(kept)


def by_delimiter(text: pl.Expr, delimiter: str, quote: str, at: str) -> pl.Expr:
    if quote:
        return text.map_elements(lambda value: split_quoted(value, delimiter, quote, at), return_dtype=pl.List(pl.String))
    if at == LEFT:
        pair = text.str.splitn(delimiter, 2)
        return pl.concat_list(pair.struct.field("field_0"), pair.struct.field("field_1"))
    if at == RIGHT:
        escaped = pl.select(pl.lit(delimiter).str.escape_regex()).item()
        pattern = "(?s)^(.*)" + escaped + "(.*)$"
        return pl.concat_list(pl.coalesce(text.str.extract(pattern, 1), text), text.str.extract(pattern, 2))
    return text.str.split(delimiter)


def by_length(text: pl.Expr, length: int, at: str) -> pl.Expr:
    size = text.str.len_chars()
    if at == LEFT:
        return pl.concat_list(text.str.slice(0, length), pl.when(size > length).then(text.str.slice(length)))
    if at == RIGHT:
        return pl.concat_list(pl.when(size > length).then(text.str.slice(0, size - length)), text.str.slice(-length))
    return text.str.extract_all("(?s).{1," + str(length) + "}")


def starts(raw: str) -> list[int]:
    found: list[int] = []
    for item in raw.replace(";", ",").split(","):
        if item.strip():
            try:
                found.append(int(item))
            except ValueError as error:
                raise EngineError("bad_value", value=item.strip(), kind="whole number", field="Positions") from error
    return sorted({0, *(value for value in found if value > 0)})


def by_positions(text: pl.Expr, edges: list[int]) -> pl.Expr:
    size = text.str.len_chars()
    pieces: list[pl.Expr] = []
    for index, start in enumerate(edges):
        end = edges[index + 1] if index + 1 < len(edges) else None
        piece = text.str.slice(start) if end is None else text.str.slice(start, end - start)
        pieces.append(pl.when(size > start).then(piece) if start > 0 else piece)
    return pl.concat_list(pieces)


def tidy(parts: pl.Expr, trim: bool) -> pl.Expr:
    return parts.list.eval(pl.element().str.strip_chars()) if trim else parts


def names_for(field: str, count: int, given: str) -> list[str]:
    typed = [name.strip() for name in given.split(",")] if given.strip() else []
    return [typed[index] if index < len(typed) and typed[index] else field + "_" + str(index + 1) for index in range(count)]


class TextToColumns(Tool):
    key = "text_to_columns"
    label = "Split Column"
    category = "Columns"
    icon = "text_to_columns.svg"
    summary = "Split a field into several columns or rows by delimiter, length, position, or a change between letters, digits and case."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("field", "Field to split", Kind.COLUMN, "", port="in"),
        Setting("method", "Split", Kind.CHOICE, BY_DELIMITER, choices=METHODS),
        Setting("delimiter", "Delimiter (\\t for tab)", Kind.TEXT, ",", visible_when=("method", BY_DELIMITER)),
        Setting("quote", "Quote character (delimiters inside quotes are kept)", Kind.TEXT, "", visible_when=("method", BY_DELIMITER)),
        Setting("length", "Number of characters", Kind.INTEGER, 1, minimum=1, visible_when=("method", BY_LENGTH)),
        Setting("positions", "Positions where a new part starts (e.g. 0, 5, 10)", Kind.TEXT, "", visible_when=("method", BY_POSITIONS)),
        Setting("at", "Split at", Kind.CHOICE, EACH, choices=OCCURRENCES),
        Setting("mode", "Into", Kind.CHOICE, COLUMNS, choices=(COLUMNS, ROWS)),
        Setting("count", "Number of columns (0 = as many as needed)", Kind.INTEGER, 2, minimum=0, visible_when=("mode", COLUMNS)),
        Setting("rest", "Extra text", Kind.CHOICE, KEEP_REST, choices=(KEEP_REST, DROP_REST), visible_when=("mode", COLUMNS)),
        Setting("names", "Names of the new fields, separated by commas (optional)", Kind.TEXT, "", visible_when=("mode", COLUMNS)),
        Setting("trim", "Trim spaces around each part", Kind.BOOLEAN, True),
        Setting("skip_empty", "Skip empty parts", Kind.BOOLEAN, False, visible_when=("mode", ROWS)),
        Setting("keep", "Keep the original field", Kind.BOOLEAN, True, visible_when=("mode", COLUMNS)),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        field = cls.require(config, "field")
        if field not in schema:
            raise EngineError("missing_column", column=field)
        if is_nested(schema[field]):
            raise EngineError("nested_field", field=field)
        text = pl.col(field) if schema[field] == pl.String else pl.col(field).cast(pl.String)
        method = str(config["method"])
        at = str(config["at"])
        joiner = ""
        fixed: int | None = None
        match method:
            case "By number of characters":
                length = int(config["length"])
                if length < 1:
                    raise EngineError("out_of_range", setting="Number of characters", minimum=1)
                parts = by_length(text, length, at)
            case "By positions":
                edges = starts(str(config["positions"]))
                parts = by_positions(text, edges)
                fixed = len(edges)
                at = EACH
            case "By delimiter":
                raw = str(config["delimiter"])
                if not raw:
                    raise EngineError("missing_setting", setting="Delimiter")
                joiner = ESCAPES.get(raw, raw)
                parts = by_delimiter(text, joiner, str(config["quote"]), at)
            case _:
                parts = by_delimiter(text.str.replace_all(TRANSITIONS[method], JOIN), BREAK, "", at)
        trim = bool(config["trim"])
        if config["mode"] == ROWS:
            parts = tidy(parts, trim)
            if at != EACH:
                parts = parts.list.drop_nulls()
            if config["skip_empty"]:
                parts = parts.list.eval(pl.element().filter(pl.element().is_not_null() & (pl.element() != "")))
            return {"out": frame.with_columns(parts.alias(field)).explode(field)}
        count = fixed if fixed is not None else 2 if at != EACH else int(config["count"])
        if count < 0:
            raise EngineError("out_of_range", setting="Number of columns", minimum=0)
        if count == 0:
            widest = frame.select(parts.list.len().max()).collect().item()
            count = max(int(widest or 1), 1)
        names = names_for(field, count, str(config["names"]))
        kept = [name for name in schema.names() if name != field or config["keep"]]
        ensure_unique([*kept, *names])
        pieces: list[pl.Expr] = []
        for index, name in enumerate(names):
            if index == count - 1 and config["rest"] == KEEP_REST and at == EACH and fixed is None:
                piece = pl.when(parts.list.len() >= count).then(parts.list.slice(index).list.join(joiner))
            else:
                piece = parts.list.get(index, null_on_oob=True)
            pieces.append(piece.str.strip_chars().alias(name) if trim else piece.alias(name))
        order: list[pl.Expr] = []
        for name in schema.names():
            if name == field:
                if config["keep"]:
                    order.append(pl.col(name))
                order.extend(pieces)
            else:
                order.append(pl.col(name))
        return {"out": frame.select(order)}
