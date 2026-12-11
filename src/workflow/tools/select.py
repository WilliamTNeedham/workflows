# docs/tools/select.md
import re

import polars as pl

from workflow.engine.datatypes import TYPE_CHOICES, TYPE_LABELS, cast
from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, Tool
from workflow.tools.fields import GROUP_CHOICES, GROUPS, ensure_unique
from workflow.tools.conditions import family

ANY_TYPE = "Keep every type"
ONLY_TYPE = "Keep only"
NOT_TYPE = "Remove"
TYPE_RULES: tuple[str, ...] = (ANY_TYPE, ONLY_TYPE, NOT_TYPE)
ANY_NAME = "Keep every name"
ONLY_NAME = "Keep names that"
NOT_NAME = "Remove names that"
NAME_RULES: tuple[str, ...] = (ANY_NAME, ONLY_NAME, NOT_NAME)
CONTAINS = "Contain"
BEGINS = "Begin with"
ENDS = "End with"
MATCHES = "Match the pattern"
NAME_HOWS: tuple[str, ...] = (CONTAINS, BEGINS, ENDS, MATCHES)
AS_LISTED = "As listed"
A_TO_Z = "A to Z"
Z_TO_A = "Z to A"
UNLISTED_FIRST = "Unlisted fields first"
ORDERS: tuple[str, ...] = (AS_LISTED, A_TO_Z, Z_TO_A, UNLISTED_FIRST)
UNCHANGED = "Unchanged"
CASES: tuple[str, ...] = (UNCHANGED, "UPPER", "lower", "Title")


def name_matches(name: str, how: str, text: str, match_case: bool) -> bool:
    if how == MATCHES:
        try:
            return re.search(text, name, 0 if match_case else re.IGNORECASE) is not None
        except re.error as error:
            raise EngineError("bad_pattern", pattern=text, text=str(error)) from error
    if not match_case:
        name, text = name.lower(), text.lower()
    match how:
        case "Begin with":
            return name.startswith(text)
        case "End with":
            return name.endswith(text)
        case _:
            return text in name


def restyled(name: str, config: Config) -> str:
    find = str(config["find"])
    if find:
        name = name.replace(find, str(config["replace_with"]))
    name = str(config["prefix"]) + name + str(config["suffix"])
    match config["rename_case"]:
        case "UPPER":
            return name.upper()
        case "lower":
            return name.lower()
        case "Title":
            return name.title()
    return name


class Select(Tool):
    key = "select"
    label = "Select Columns"
    category = "Columns"
    icon = "select.svg"
    summary = "Keep, drop, rename, reorder and change the type of fields, one by one or by rule."
    inputs = (Port("in", "Input"),)
    outputs = (Port("out", "Output"),)
    settings = (
        Setting(
            "fields",
            "Fields",
            Kind.TABLE,
            columns=(
                Setting("field", "Field", Kind.COLUMN, "", port="in"),
                Setting("keep", "Keep", Kind.BOOLEAN, True),
                Setting("rename", "Rename to", Kind.TEXT, ""),
                Setting("type", "Type", Kind.CHOICE, "", choices=TYPE_CHOICES, labels=TYPE_LABELS),
            ),
        ),
        Setting("keep_unlisted", "Keep fields that are not listed", Kind.BOOLEAN, True),
        Setting("order", "Order of the fields", Kind.CHOICE, AS_LISTED, choices=ORDERS),
        Setting("type_rule", "Fields not listed: by type", Kind.CHOICE, ANY_TYPE, choices=TYPE_RULES, visible_when=("keep_unlisted", True)),
        Setting("type_group", "Type", Kind.CHOICE, GROUP_CHOICES[0], choices=GROUP_CHOICES, visible_when=("type_rule", (ONLY_TYPE, NOT_TYPE))),
        Setting("name_rule", "Fields not listed: by name", Kind.CHOICE, ANY_NAME, choices=NAME_RULES, visible_when=("keep_unlisted", True)),
        Setting("name_how", "Names that", Kind.CHOICE, CONTAINS, choices=NAME_HOWS, visible_when=("name_rule", (ONLY_NAME, NOT_NAME))),
        Setting("name_text", "Text or pattern", Kind.TEXT, "", visible_when=("name_rule", (ONLY_NAME, NOT_NAME))),
        Setting("match_case", "Match case", Kind.BOOLEAN, False, visible_when=("name_rule", (ONLY_NAME, NOT_NAME))),
        Setting("prefix", "Add this before every name that has no new name", Kind.TEXT, ""),
        Setting("suffix", "Add this after every name that has no new name", Kind.TEXT, ""),
        Setting("find", "In those names, replace", Kind.TEXT, ""),
        Setting("replace_with", "With", Kind.TEXT, ""),
        Setting("rename_case", "Change the case of those names", Kind.CHOICE, UNCHANGED, choices=CASES),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        frame = inputs.one("in")
        schema = frame.collect_schema()
        listed: set[str] = set()
        chosen: list[tuple[str, pl.Expr]] = []
        for row in config["fields"]:
            field = str(row.get("field", "")).strip()
            if not field:
                continue
            if field not in schema:
                raise EngineError("missing_column", column=field)
            listed.add(field)
            if not row.get("keep", True):
                continue
            expr = cast(pl.col(field), str(row.get("type", "")), schema[field])
            rename = str(row.get("rename", "")).strip()
            chosen.append((rename or restyled(field, config), expr))
        rest: list[tuple[str, pl.Expr]] = []
        if config["keep_unlisted"]:
            for name in schema.names():
                if name not in listed and cls.passes(config, name, schema[name]):
                    rest.append((restyled(name, config), pl.col(name)))
        match config["order"]:
            case "Unlisted fields first":
                ordered = rest + chosen
            case "A to Z" | "Z to A":
                ordered = sorted(chosen + rest, key=lambda pair: pair[0].lower(), reverse=config["order"] == Z_TO_A)
            case _:
                ordered = chosen + rest
        ensure_unique([name for name, _ in ordered])
        return {"out": frame.select([expr.alias(name) for name, expr in ordered])}

    @classmethod
    def passes(cls, config: Config, name: str, dtype: pl.DataType) -> bool:
        rule = config["type_rule"]
        if rule != ANY_TYPE:
            inside = family(dtype) is GROUPS[str(config["type_group"])]
            if inside != (rule == ONLY_TYPE):
                return False
        rule = config["name_rule"]
        if rule != ANY_NAME:
            matched = name_matches(name, str(config["name_how"]), str(config["name_text"]), bool(config["match_case"]))
            if matched != (rule == ONLY_NAME):
                return False
        return True
