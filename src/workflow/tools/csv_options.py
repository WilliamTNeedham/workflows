# docs/tools/csv_options.md
import codecs
import re
from dataclasses import replace
from pathlib import Path

import polars as pl

from workflow.engine.datatypes import TYPE_CHOICES, TYPE_LABELS, TYPES
from workflow.engine.messages import EngineError
from workflow.engine.settings import Condition, Kind, Setting
from workflow.engine.tool import Config
from workflow.tools import formats

UTF8 = "utf-8"
LOSSY = "utf-8-lossy"
CUSTOM = "custom"
AUTO = "auto"
SAMPLE_BYTES = 65_536
SAMPLE_LINES = 20
CANDIDATES: tuple[str, ...] = (",", ";", "\t", "|")
ALIASES: dict[str, str] = {"\\t": "\t", "tab": "\t", "TAB": "\t"}
QUOTES: dict[str, str | None] = {"double": '"', "single": "'", "none": None}
QUOTE_LABELS: dict[str, str] = {"double": 'Double quote (")', "single": "Single quote (')", "none": "None"}
DELIMITERS: tuple[str, ...] = (AUTO, ",", ";", "\t", "|", " ", ":", CUSTOM)
DELIMITER_LABELS: dict[str, str] = {
    AUTO: "Detect automatically",
    ",": "Comma",
    ";": "Semicolon",
    "\t": "Tab",
    "|": "Pipe",
    " ": "Space",
    ":": "Colon",
    CUSTOM: "Custom",
}
ENCODING_LABELS: dict[str, str] = {
    UTF8: "Unicode (UTF-8)",
    LOSSY: "Unicode (UTF-8), replace invalid characters",
    "windows-1252": "Western European (Windows-1252)",
    "iso-8859-1": "Western European (ISO 8859-1)",
    "iso-8859-15": "Western European (ISO 8859-15)",
    "windows-1250": "Central European (Windows-1250)",
    "windows-1251": "Cyrillic (Windows-1251)",
    "utf-16": "Unicode (UTF-16)",
    "shift_jis": "Japanese (Shift JIS)",
    "gb18030": "Chinese Simplified (GB18030)",
    "big5": "Chinese Traditional (Big5)",
    "euc-kr": "Korean (EUC-KR)",
    "cp437": "DOS (code page 437)",
    "mac-roman": "Mac Roman",
}
ENCODINGS: tuple[str, ...] = tuple(ENCODING_LABELS)
TYPE_COLUMNS: tuple[Setting, ...] = (
    Setting("field", "Column", Kind.TEXT, ""),
    Setting("type", "Type", Kind.CHOICE, "String", choices=TYPE_CHOICES[1:], labels=TYPE_LABELS),
)

ALL: tuple[Setting, ...] = (
    Setting("delimiter", "Delimiter", Kind.CHOICE, AUTO, choices=DELIMITERS, labels=DELIMITER_LABELS),
    Setting("custom_delimiter", "Custom delimiter", Kind.TEXT, "", visible_when=("delimiter", CUSTOM)),
    Setting("header", "First row has column names", Kind.BOOLEAN, True),
    Setting("skip_rows", "Skip rows at the top", Kind.INTEGER, 0, minimum=0),
    Setting("skip_after_header", "Skip rows after the column names", Kind.INTEGER, 0, minimum=0),
    Setting("quote", "Quote character", Kind.CHOICE, "double", choices=tuple(QUOTES), labels=QUOTE_LABELS),
    Setting("encoding", "File encoding", Kind.CHOICE, UTF8, choices=ENCODINGS, labels=ENCODING_LABELS),
    Setting("decimal_comma", "Numbers use a comma as the decimal mark", Kind.BOOLEAN, False),
    Setting("comment", "Ignore lines starting with", Kind.TEXT, ""),
    Setting("null_values", "Treat these values as missing (one per line)", Kind.MULTILINE, ""),
    Setting("detect_types", "Detect column types", Kind.BOOLEAN, True),
    Setting("parse_dates", "Detect dates", Kind.BOOLEAN, True, visible_when=("detect_types", True)),
    Setting("infer_length", "Rows used to detect types (0 = all)", Kind.INTEGER, 10_000, minimum=0),
    Setting("truncate_ragged", "Drop extra values in rows that are too long", Kind.BOOLEAN, False),
    Setting("ignore_errors", "Turn values that do not fit their type into missing values", Kind.BOOLEAN, False),
    Setting("types", "Column types (override detection)", Kind.TABLE, columns=TYPE_COLUMNS),
)
DEFAULTS: dict[str, object] = {setting.key: setting.initial() for setting in ALL}
SHARED: frozenset[str] = frozenset({"header", "skip_rows", "infer_length"})
TEXT_ONLY: frozenset[str] = frozenset(
    {"delimiter", "custom_delimiter", "header", "quote", "null_values", "detect_types", "parse_dates", "types", "decimal_comma"}
)


def scoped(setting: Setting, csv: Condition | None, wide: Condition | None) -> Setting:
    own = wide if setting.key in SHARED else csv
    if own is None:
        return setting
    if setting.visible_when is None:
        return replace(setting, visible_when=own)
    return replace(setting, visible_when=own, also_when=setting.visible_when)


def settings(csv: Condition | None = None, wide: Condition | None = None, text_only: bool = False) -> tuple[Setting, ...]:
    chosen = [setting for setting in ALL if not text_only or setting.key in TEXT_ONLY]
    return tuple(scoped(setting, csv, wide) for setting in chosen)


def option(config: Config, key: str) -> object:
    return config.get(key, DEFAULTS[key])


def codec_of(encoding: str) -> str:
    try:
        return codecs.lookup(encoding).name
    except LookupError as error:
        raise EngineError("unknown_encoding", encoding=encoding) from error


def sample_text(source: Path | bytes, encoding: str) -> str:
    if isinstance(source, bytes):
        head = source[:SAMPLE_BYTES]
    else:
        with source.open("rb") as handle:
            head = handle.read(SAMPLE_BYTES)
    return head.decode(codec_of(UTF8 if encoding == LOSSY else encoding), errors="replace")


def sniff(text: str, quote: str | None, skip: int, comment: str) -> str:
    lines = [line for line in text.splitlines()[skip:] if line.strip() and not (comment and line.startswith(comment))]
    lines = lines[:SAMPLE_LINES]
    if not lines:
        return ","
    unquoted = [re.sub(re.escape(quote) + "[^" + re.escape(quote) + "]*" + re.escape(quote), "", line) for line in lines] if quote else lines
    best = ","
    best_score = (False, 0)
    for candidate in CANDIDATES:
        counts = [line.count(candidate) for line in unquoted]
        score = (len(set(counts)) == 1 and counts[0] > 0, min(counts))
        if score > best_score:
            best, best_score = candidate, score
    return best


def separator(config: Config, sample: str, quote: str | None) -> str:
    chosen = str(option(config, "delimiter") or AUTO)
    if chosen == AUTO:
        return sniff(sample, quote, int(option(config, "skip_rows")), str(option(config, "comment")))
    if chosen == CUSTOM:
        chosen = str(option(config, "custom_delimiter"))
    chosen = formats.DELIMITERS.get(chosen, chosen)
    if len(chosen) != 1:
        raise EngineError("bad_delimiter", value=chosen)
    return chosen


def null_markers(text: object) -> list[str] | None:
    found = [line.rstrip("\r") for line in str(text or "").split("\n") if line.rstrip("\r")]
    return found or None


def overrides(rows: object) -> dict[str, pl.DataType] | None:
    found: dict[str, pl.DataType] = {}
    for row in rows if isinstance(rows, list) else []:
        field = str(row.get("field", "")).strip()
        name = str(row.get("type", ""))
        if not field or not name:
            continue
        dtype = TYPES.get(name)
        if dtype is None:
            raise EngineError("unknown_type", type=name)
        found[field] = dtype
    return found or None


def scan(source: Path | bytes, config: Config) -> pl.LazyFrame:
    encoding = str(option(config, "encoding") or UTF8)
    quote = QUOTES.get(str(option(config, "quote")), '"')
    sample = sample_text(source, encoding)
    mark = separator(config, sample, quote)
    decimal_comma = bool(option(config, "decimal_comma"))
    if decimal_comma and mark == ",":
        raise EngineError("decimal_comma_delimiter")
    if encoding not in (UTF8, LOSSY):
        raw = source if isinstance(source, bytes) else source.read_bytes()
        source = raw.decode(codec_of(encoding), errors="replace").encode("utf-8")
    length = int(option(config, "infer_length"))
    return pl.scan_csv(
        source,
        separator=mark,
        has_header=bool(option(config, "header")),
        skip_rows=int(option(config, "skip_rows")),
        skip_rows_after_header=int(option(config, "skip_after_header")),
        quote_char=quote,
        encoding="utf8-lossy" if encoding == LOSSY else "utf8",
        decimal_comma=decimal_comma,
        comment_prefix=str(option(config, "comment")) or None,
        null_values=null_markers(option(config, "null_values")),
        infer_schema=bool(option(config, "detect_types")),
        try_parse_dates=bool(option(config, "parse_dates")),
        infer_schema_length=length if length > 0 else None,
        truncate_ragged_lines=bool(option(config, "truncate_ragged")),
        ignore_errors=bool(option(config, "ignore_errors")),
        schema_overrides=overrides(option(config, "types")),
    )
