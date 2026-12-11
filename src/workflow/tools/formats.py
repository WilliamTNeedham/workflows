# docs/tools/formats.md
from pathlib import PurePath

from workflow.engine.messages import EngineError

AUTO = "auto"
CSV = "csv"
EXCEL = "excel"
PARQUET = "parquet"
JSON = "json"
JSON_LINES = "json lines"
ARROW = "arrow"

FORMAT_LABELS: dict[str, str] = {
    AUTO: "Detect from the file name",
    CSV: "CSV or text (delimited)",
    EXCEL: "Excel workbook",
    PARQUET: "Parquet",
    JSON: "JSON",
    JSON_LINES: "JSON Lines",
    ARROW: "Arrow (IPC / Feather)",
}
READ_FORMATS: tuple[str, ...] = (AUTO, CSV, EXCEL, PARQUET, JSON, JSON_LINES, ARROW)
WRITE_FORMATS: tuple[str, ...] = READ_FORMATS

SUFFIXES: dict[str, str] = {
    ".csv": CSV,
    ".tsv": CSV,
    ".txt": CSV,
    ".tab": CSV,
    ".parquet": PARQUET,
    ".pq": PARQUET,
    ".jsonl": JSON_LINES,
    ".ndjson": JSON_LINES,
    ".json": JSON,
    ".arrow": ARROW,
    ".ipc": ARROW,
    ".feather": ARROW,
    ".xlsx": EXCEL,
    ".xlsm": EXCEL,
    ".xlsb": EXCEL,
    ".xls": EXCEL,
    ".ods": EXCEL,
}
PACKED: frozenset[str] = frozenset({".gz", ".zst"})
WEB_PREFIXES: tuple[str, ...] = ("http://", "https://")
DELIMITERS: dict[str, str] = {"\\t": "\t", "tab": "\t", "TAB": "\t"}

READ_FILTER = (
    "Data files (*.csv *.tsv *.txt *.tab *.xlsx *.xlsm *.xlsb *.xls *.ods *.parquet *.pq *.json *.jsonl *.ndjson *.arrow *.ipc *.feather *.gz *.zst);;"
    "All files (*)"
)
WRITE_FILTER = "Data files (*.csv *.tsv *.txt *.xlsx *.parquet *.json *.jsonl *.arrow);;All files (*)"


def is_web(text: str) -> bool:
    return text.lower().startswith(WEB_PREFIXES)


def suffix_of(path: PurePath) -> str:
    suffixes = [suffix.lower() for suffix in path.suffixes]
    if len(suffixes) > 1 and suffixes[-1] in PACKED:
        return suffixes[-2]
    return suffixes[-1] if suffixes else ""


def format_of(path: PurePath) -> str | None:
    return SUFFIXES.get(suffix_of(path))


def detect(path: PurePath, chosen: str) -> str:
    if chosen and chosen != AUTO:
        return chosen
    found = format_of(path)
    if found is None:
        raise EngineError("unknown_format", path=path)
    return found

