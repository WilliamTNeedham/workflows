# docs/tools/cleanse.md
import unicodedata

import polars as pl

from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool, require_columns

CASES: tuple[str, ...] = ("Unchanged", "Upper", "Lower", "Title", "Sentence")
LINE_BREAKS = r"[\r\n\t\u000b\u000c\u0085  ]+"
NON_PRINTING = r"[\p{Cc}\p{Cf}]"
PUNCTUATION = r"[\p{P}\p{S}]"
CLASS_SPECIAL = r"\[]^-&~"


def without_accents(value: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKD", value) if not unicodedata.combining(char))


def class_of(chars: str) -> str:
    return "[" + "".join("\\" + char if char in CLASS_SPECIAL else char for char in chars) + "]"


def removals(config: Config) -> list[str]:
    found: list[str] = []
    if config["remove_digits"]:
        found.append(r"\p{Nd}")
    if config["remove_letters"]:
        found.append(r"\p{L}")
    if config["remove_punctuation"]:
        found.append(PUNCTUATION)
    if config["remove_spaces"]:
        found.append(r"\s")
    if str(config["remove_chars"]):
        found.append(class_of(str(config["remove_chars"])))
    return found


def clean_text(expr: pl.Expr, config: Config) -> pl.Expr:
    if config["line_breaks"]:
        expr = expr.str.replace_all(LINE_BREAKS, " ")
    if config["nonprinting"]:
        expr = expr.str.replace_all(NON_PRINTING, "")
    for pattern in removals(config):
        expr = expr.str.replace_all(pattern, "")
    if config["accents"]:
        expr = expr.map_elements(without_accents, return_dtype=pl.String)
    if config["collapse"]:
        expr = expr.str.replace_all(r"\s+", " ")
    if config["trim"]:
        expr = expr.str.strip_chars()
    match config["case"]:
        case "Upper":
            expr = expr.str.to_uppercase()
        case "Lower":
            expr = expr.str.to_lowercase()
        case "Title":
            expr = expr.str.to_titlecase()
        case "Sentence":
            lowered = expr.str.to_lowercase()
            expr = pl.concat_str(lowered.str.slice(0, 1).str.to_uppercase(), lowered.str.slice(1))
    if config["empty_to_null"]:
        expr = pl.when(expr == "").then(None).otherwise(expr)
    if config["blank_nulls"]:
        expr = expr.fill_null("")
    return expr


def is_empty(name: str, dtype: pl.DataType) -> pl.Expr:
    column = pl.col(name)
    if dtype == pl.String:
        return column.is_null() | (column.str.strip_chars() == "")
    return column.is_null()


class Cleanse(Tool):
    key = "cleanse"
    label = "Clean Values"
    category = "Clean Up"
    icon = "cleanse.svg"
    summary = "Trim and tidy text, strip characters, fix case, handle nulls and drop empty rows or columns."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting("fields", "Fields (empty means every field)", Kind.COLUMNS, port="in"),
        Setting("trim", "Trim leading and trailing spaces", Kind.BOOLEAN, True),
        Setting("collapse", "Collapse repeated spaces", Kind.BOOLEAN, False),
        Setting("line_breaks", "Replace line breaks and tabs with a space", Kind.BOOLEAN, False),
        Setting("nonprinting", "Remove non-printable characters", Kind.BOOLEAN, False),
        Setting("accents", "Remove accents (é becomes e)", Kind.BOOLEAN, False),
        Setting("remove_spaces", "Remove all spaces", Kind.BOOLEAN, False),
        Setting("remove_digits", "Remove digits", Kind.BOOLEAN, False),
        Setting("remove_letters", "Remove letters", Kind.BOOLEAN, False),
        Setting("remove_punctuation", "Remove punctuation and symbols", Kind.BOOLEAN, False),
        Setting("remove_chars", "Remove these characters", Kind.TEXT, ""),
        Setting("case", "Change case", Kind.CHOICE, "Unchanged", choices=CASES),
        Setting("empty_to_null", "Replace empty text with null", Kind.BOOLEAN, False),
        Setting("blank_nulls", "Replace null text with blank", Kind.BOOLEAN, False),
        Setting("zero_nulls", "Replace null numbers with 0", Kind.BOOLEAN, False),
        Setting("nan_nulls", "Replace NaN and infinity in decimal numbers with null", Kind.BOOLEAN, False),
        Setting("drop_empty_rows", "Drop rows where every field is empty", Kind.BOOLEAN, False),
        Setting("drop_empty_columns", "Drop fields that have no values", Kind.BOOLEAN, False),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        fields = list(config["fields"]) or schema.names()
        require_columns(frame, fields)
        changes: list[pl.Expr] = []
        for name in fields:
            dtype = schema[name]
            expr = pl.col(name)
            if dtype == pl.String:
                expr = clean_text(expr, config)
            elif dtype.is_float() and config["nan_nulls"]:
                expr = pl.when(expr.is_nan() | expr.is_infinite()).then(None).otherwise(expr)
            if dtype.is_numeric() and config["zero_nulls"]:
                expr = expr.fill_null(0)
            changes.append(expr.alias(name))
        frame = frame.with_columns(changes)
        if config["drop_empty_rows"] and fields:
            frame = frame.filter(~pl.all_horizontal([is_empty(name, schema[name]) for name in fields]))
        if config["drop_empty_columns"] and fields:
            filled = frame.select([(~is_empty(name, schema[name])).any().alias(name) for name in fields]).collect().row(0, named=True)
            frame = frame.select([name for name in schema.names() if filled.get(name, True)])
        return {"out": frame}
