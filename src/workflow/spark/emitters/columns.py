# docs/spark/emitters.md
import polars as pl

from workflow.engine.datatypes import TYPES
from workflow.engine.messages import EngineError
from workflow.engine.tool import Config
from workflow.formula.lexer import field_reference
from workflow.formula.parser import Expression, FieldRef, parse
from workflow.formula.rows import row_reference
from workflow.spark.code import Doc, Text, call, chain, join, mapping, method, py
from workflow.spark.emitters.common import fields_of, names, window, with_columns
from workflow.spark.emitters.rows import fresh
from workflow.spark.expr import Expr, binary, code, col, f, lit, raw, ref, when
from workflow.spark.formula import Translator, regex_literal
from workflow.spark.notebook import Step
from workflow.spark.types import is_datetime, is_nested, is_text, spark_type
from workflow.tools import record_id as numbering
from workflow.tools import text_to_columns as splitting
from workflow.tools.fields import ensure_new, ensure_unique
from workflow.tools.multi_field_formula import ADD, PLACEHOLDER
from workflow.tools.multi_row_formula import ZEROS
from workflow.tools.select import Z_TO_A, Select, restyled

TRUE_WORDS = ("true", "yes", "1")
FALSE_WORDS = ("false", "no", "0")
TIME_OF_DAY = "HH:mm:ss"


def type_cast(value: Expr, name: str, source: pl.DataType) -> tuple[Expr, pl.DataType]:
    if not name:
        return value, source
    target = TYPES.get(name)
    if target is None:
        raise EngineError("unknown_type", type=name)
    if is_text(source):
        match name:
            case "Date":
                return f("to_date", value), target
            case "Datetime":
                return f("to_timestamp", value), target
            case "Boolean":
                lowered = f("lower", f("trim", value))
                yes = lowered.method("isin", *(py(word) for word in TRUE_WORDS))
                no = lowered.method("isin", *(py(word) for word in FALSE_WORDS))
                return when([(yes, raw(True)), (no, raw(False))], None), target
    if name == "Time":
        if is_datetime(source):
            return f("date_format", value, py(TIME_OF_DAY)), target
        return value, target
    if spark_type(source) == spark_type(target):
        return value, target
    return value.cast(spark_type(target)), target


def references(node: object) -> set[str]:
    found: set[str] = set()
    stack: list[object] = [node]
    while stack:
        item = stack.pop()
        if isinstance(item, FieldRef):
            found.add(item.name)
        elif isinstance(item, tuple):
            stack.extend(item)
        elif hasattr(item, "__dataclass_fields__"):
            stack.extend(getattr(item, key) for key in item.__dataclass_fields__)
    return found


def typed(translator: Translator, tree: Expression, kind: str) -> tuple[Expr, pl.DataType]:
    return type_cast(translator.translate(tree), kind, translator.dtype(tree))


def formula(step: Step) -> None:
    rows = step.config["formulas"]
    if not rows:
        raise EngineError("missing_setting", setting="Formulas")
    schema = dict(step.schema("in"))
    ops: list[Doc] = []
    batch: list[tuple[str, Expr]] = []
    made: set[str] = set()
    for row in rows:
        field = str(row.get("field", "")).strip()
        if not field:
            raise EngineError("missing_setting", setting="Output field")
        tree = parse(str(row.get("expression", "")))
        value, dtype = typed(Translator(pl.Schema(schema)), tree, str(row.get("type", "")))
        if field in made or references(tree) & made:
            ops.append(with_columns(batch))
            batch = []
            made = set()
        batch.append((field, value.column()))
        made.add(field)
        schema[field] = dtype
    ops.append(with_columns(batch))
    step.set("out", chain(step.frame("in"), *ops))


def formula_for_each(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    fields = fields_of(schema, names(config["fields"]))
    if not fields:
        raise EngineError("missing_setting", setting="Fields")
    source = step.require("expression")
    adding = config["output"] == ADD
    translator = Translator(schema)
    pairs: list[tuple[str, Expr]] = []
    for name in fields:
        tree = parse(source.replace(PLACEHOLDER, field_reference(name)))
        value, _ = typed(translator, tree, str(config["type"]))
        target = str(config["prefix"]) + name + str(config["suffix"]) if adding else name
        pairs.append((target, value.column()))
    step.set("out", chain(step.frame("in"), with_columns(pairs)))


def formula_across_rows(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    field = step.require("field")
    groups = fields_of(schema, names(config["group_by"]))
    zeros = config["missing"] == ZEROS
    row = fresh(schema, "_row")
    rows = step.local("rows")
    used: list[bool] = []

    def default(name: str) -> list[str]:
        if not zeros:
            return []
        if schema[name].is_numeric():
            return ["0"]
        return ['""'] if is_text(schema[name]) else []

    def resolve(name: str) -> Expr | None:
        found = row_reference(name)
        if found is None:
            return None
        offset, source = found
        if source not in schema:
            raise EngineError("formula_unknown_field", field=source)
        if offset == 0:
            return col(source)
        used.append(True)
        shifted = call("F.lag" if offset < 0 else "F.lead", ref(source), str(abs(offset)), *default(source))
        return code(join(shifted, method("over", rows)))

    def typing(name: str) -> pl.Expr | None:
        found = row_reference(name)
        return pl.col(found[1]) if found is not None and found[1] in schema else None

    value, _ = typed(Translator(schema, resolve, typing), parse(step.require("expression")), str(config["type"]))
    frame = step.frame("in")
    if not used:
        step.set("out", chain(frame, method("withColumn", py(field), value.column().doc)))
        return
    step.code.assign(rows, window(step, groups, py(row)))
    ops = [
        method("withColumn", py(row), "F.monotonically_increasing_id()"),
        method("withColumn", py(field), value.column().doc),
        method("drop", py(row)),
    ]
    step.set("out", chain(frame, *ops))


def select_columns(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    listed: set[str] = set()
    chosen: list[tuple[str, str, str]] = []
    for row in config["fields"]:
        field = str(row.get("field", "")).strip()
        if not field:
            continue
        if field not in schema:
            raise EngineError("missing_column", column=field)
        listed.add(field)
        if row.get("keep", True):
            chosen.append((str(row.get("rename", "")).strip() or restyled(field, config), field, str(row.get("type", ""))))
    rest: list[tuple[str, str, str]] = []
    if config["keep_unlisted"]:
        rest = [(restyled(name, config), name, "") for name in schema.names() if name not in listed and Select.passes(config, name, schema[name])]
    match config["order"]:
        case "Unlisted fields first":
            ordered = rest + chosen
        case "A to Z" | "Z to A":
            ordered = sorted(chosen + rest, key=lambda item: item[0].lower(), reverse=config["order"] == Z_TO_A)
        case _:
            ordered = chosen + rest
    ensure_unique([name for name, _, _ in ordered])
    values = [(name, source, type_cast(col(source), kind, schema[source])[0]) for name, source, kind in ordered]
    plain = [value.doc == col(source).doc for _, source, value in values]
    kept = [source for _, source, _ in values]
    frame = step.frame("in")
    if all(plain) and kept == [name for name in schema.names() if name in kept]:
        ops: list[Doc] = []
        dropped = [name for name in schema.names() if name not in kept]
        if dropped:
            ops.append(method("drop", *(py(name) for name in dropped)))
        renamed = [(py(source), py(name)) for name, source, _ in values if name != source]
        if len(renamed) == 1:
            ops.append(method("withColumnRenamed", *renamed[0]))
        elif renamed:
            ops.append(method("withColumnsRenamed", mapping(renamed)))
        step.set("out", chain(frame, *ops) if ops else Text(frame))
        return
    docs: list[Doc] = []
    for (name, source, value), unchanged in zip(values, plain):
        docs.append(Text(ref(name)) if unchanged and name == source else value.alias(name).doc)
    step.set("out", chain(frame, method("select", *docs)))


def counter(step: Step, schema: pl.Schema) -> Expr:
    config = step.config
    groups = fields_of(schema, names(config["group_by"]))
    over = window(step, groups, "F.monotonically_increasing_id()")
    number = code(join("F.row_number().over(", over, ")"))
    start = int(config["start"])
    size = int(config["step"])
    if size != 1:
        number = binary("+", binary("*", binary("-", number, raw(1)), raw(size)), raw(start))
    elif start > 1:
        number = binary("+", number, raw(start - 1))
    elif start < 1:
        number = binary("-", number, raw(1 - start))
    if config["format"] == numbering.PADDED:
        pattern = str(config["prefix"]).replace("%", "%%") + "%0" + str(int(config["width"])) + "d"
        return f("format_string", py(pattern), number)
    return number


def row_number(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    name = step.require("field")
    ensure_new(schema, name)
    value = counter(step, schema)
    frame = step.frame("in")
    match config["position"]:
        case numbering.LAST:
            step.set("out", chain(frame, method("withColumn", py(name), value.doc)))
        case numbering.AFTER:
            after = step.require("after")
            fields_of(schema, [after])
            columns = schema.names()
            cut = columns.index(after) + 1
            docs = [Text(ref(column)) for column in columns[:cut]] + [value.alias(name).doc] + [Text(ref(column)) for column in columns[cut:]]
            step.set("out", chain(frame, method("select", *docs)))
        case _:
            step.set("out", chain(frame, method("select", value.alias(name).doc, py("*"))))


def quoted_pattern(delimiter: str, quote: str) -> str:
    q = regex_literal(quote)
    return regex_literal(delimiter) + "(?=(?:[^" + q + "]*" + q + "[^" + q + "]*" + q + ")*[^" + q + "]*$)"


def unquote(part: Expr, quote: str) -> Expr:
    q = regex_literal(quote)
    return f("regexp_replace", part, py(q + "(" + q + ")?"), py("$1"))


def rest_of(text: Expr, start: int) -> Expr:
    return f("substr", text, lit(start + 1))


def by_length(text: Expr, length: int, at: str) -> Expr:
    if length < 1:
        raise EngineError("out_of_range", setting="Number of characters", minimum=1)
    longer = binary(">", f("length", text), raw(length))
    if at == splitting.LEFT:
        return f("array", f("substring", text, "1", str(length)), when([(longer, rest_of(text, length))], None))
    if at == splitting.RIGHT:
        head = f("substr", text, lit(1), binary("-", f("length", text), raw(length)))
        return f("array", when([(longer, head)], None), f("substring", text, str(-length), str(length)))
    return f("regexp_extract_all", text, lit("(?s).{1," + str(length) + "}"), "0")


def by_positions(text: Expr, edges: list[int]) -> Expr:
    pieces: list[Expr] = []
    for index, start in enumerate(edges):
        end = edges[index + 1] if index + 1 < len(edges) else None
        piece = rest_of(text, start) if end is None else f("substring", text, str(start + 1), str(end - start))
        pieces.append(when([(binary(">", f("length", text), raw(start)), piece)], None) if start > 0 else piece)
    return f("array", *pieces)


def by_pattern(text: Expr, delimiter: str, pattern: str, at: str, limit: int) -> Expr:
    if at == splitting.LEFT:
        return f("split", text, py(pattern), "2")
    if at == splitting.RIGHT:
        found = text.method("contains", py(delimiter)) if pattern == regex_literal(delimiter) else text.method("rlike", py(pattern))
        before = f("regexp_extract", text, py("(?s)^(.*)" + pattern), "1")
        after = f("regexp_extract", text, py("(?s)^.*" + pattern + "(.*)$"), "1")
        return f("array", when([(found, before)], text), when([(found, after)], None))
    if limit:
        return f("split", text, py(pattern), str(limit))
    return f("split", text, py(pattern))


def parts_of(config: Config, text: Expr, limit: int) -> Expr:
    kind = str(config["method"])
    at = str(config["at"])
    match kind:
        case splitting.BY_LENGTH:
            return by_length(text, int(config["length"]), at)
        case splitting.BY_POSITIONS:
            return by_positions(text, splitting.starts(str(config["positions"])))
        case splitting.BY_DELIMITER:
            given = str(config["delimiter"])
            if not given:
                raise EngineError("missing_setting", setting="Delimiter")
            delimiter = splitting.ESCAPES.get(given, given)
            quote = str(config["quote"])
            pattern = quoted_pattern(delimiter, quote) if quote else regex_literal(delimiter)
            return by_pattern(text, delimiter, pattern, at, limit)
    marked = f("regexp_replace", text, py(splitting.TRANSITIONS[kind]), py("$1" + splitting.BREAK + "$2"))
    return by_pattern(marked, splitting.BREAK, splitting.BREAK, at, limit)


def tidy(piece: Expr, quote: str, trim: bool) -> Expr:
    if quote:
        piece = unquote(piece, quote)
    return f("trim", piece) if trim else piece


def split_column(step: Step) -> None:
    config = step.config
    schema = step.schema("in")
    field = step.require("field")
    fields_of(schema, [field])
    if is_nested(schema[field]):
        raise EngineError("nested_field", field=field)
    text = col(field) if is_text(schema[field]) else col(field).cast("string")
    kind = str(config["method"])
    at = str(config["at"]) if kind != splitting.BY_POSITIONS else splitting.EACH
    trim = bool(config["trim"])
    quote = str(config["quote"]) if kind == splitting.BY_DELIMITER else ""
    frame = step.frame("in")
    if config["mode"] == splitting.ROWS:
        parts = parts_of(config, text, 0)
        element = tidy(code("part"), quote, trim)
        if element.doc != code("part").doc:
            parts = f("transform", parts, join("lambda part: ", element.doc))
        if config["skip_empty"]:
            parts = f("filter", parts, 'lambda part: part.isNotNull() & (part != "")')
        elif at != splitting.EACH:
            parts = f("filter", parts, "lambda part: part.isNotNull()")
        step.set("out", chain(frame, method("withColumn", py(field), f("explode_outer", parts).doc)))
        return
    keep = bool(config["keep"])
    kept = [name for name in schema.names() if name != field or keep]
    count = len(step.out_schema("out")) - len(kept)
    produced = splitting.names_for(field, count, str(config["names"]))
    ensure_unique([*kept, *produced])
    rest = config["rest"] == splitting.KEEP_REST and at == splitting.EACH and kind != splitting.BY_POSITIONS
    by_size = kind == splitting.BY_LENGTH
    parts = parts_of(config, text, count if rest and not by_size else 0)
    holder = step.local("parts")
    step.code.assign(holder, parts.doc)
    pieces: list[Doc] = []
    for index, name in enumerate(produced):
        piece = code(holder).index(index)
        if rest and index == count - 1:
            if by_size:
                start = index * int(config["length"])
                piece = when([(binary(">", f("length", text), raw(start)), rest_of(text, start))], None)
            elif kind in splitting.TRANSITIONS:
                piece = f("translate", piece, py(splitting.BREAK), py(""))
        pieces.append(tidy(piece, quote, trim).alias(name).doc)
    docs: list[Doc] = []
    for name in schema.names():
        if name == field:
            if keep:
                docs.append(Text(ref(name)))
            docs.extend(pieces)
        else:
            docs.append(Text(ref(name)))
    step.set("out", chain(frame, method("select", *docs)))


COLUMN_EMITTERS = {
    "formula": formula,
    "multi_field_formula": formula_for_each,
    "multi_row_formula": formula_across_rows,
    "select": select_columns,
    "record_id": row_number,
    "text_to_columns": split_column,
}
