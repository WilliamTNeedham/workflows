# docs/tools/output_data.md
import json
import re
from pathlib import Path, PurePath

import polars as pl
from xlsxwriter.exceptions import XlsxWriterException

from workflow.engine.messages import EngineError
from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Config, Context, Inputs, Outputs, Port, State, Tool, require_columns
from workflow.tools import csv_options, formats

OVERWRITE = "overwrite"
APPEND = "append"
FAIL = "fail"
EXISTS_CHOICES: tuple[str, ...] = (OVERWRITE, APPEND, FAIL)
EXISTS_LABELS: dict[str, str] = {
    OVERWRITE: "Replace the file",
    APPEND: "Add to the end of the file (CSV and JSON Lines)",
    FAIL: "Stop with an error",
}
APPENDABLE: tuple[str, ...] = (formats.CSV, formats.JSON_LINES)
UTF8 = "utf-8"
UTF8_BOM = "utf-8-bom"
WRITE_ENCODINGS: tuple[str, ...] = (UTF8, UTF8_BOM, "windows-1252", "iso-8859-1", "utf-16")
WRITE_ENCODING_LABELS: dict[str, str] = {
    UTF8: "Unicode (UTF-8)",
    UTF8_BOM: "Unicode (UTF-8) with byte order mark (opens correctly in Excel)",
    "windows-1252": "Western European (Windows-1252)",
    "iso-8859-1": "Western European (ISO 8859-1)",
    "utf-16": "Unicode (UTF-16)",
}
QUOTE_STYLES: tuple[str, ...] = ("necessary", "always", "non_numeric", "never")
QUOTE_STYLE_LABELS: dict[str, str] = {
    "necessary": "Only when needed",
    "always": "Around every value",
    "non_numeric": "Around text and dates, not numbers",
    "never": "Never",
}
LINE_ENDINGS: dict[str, str] = {"lf": "\n", "crlf": "\r\n"}
LINE_ENDING_LABELS: dict[str, str] = {"lf": "Unix (LF)", "crlf": "Windows (CR LF)"}
TEXT_COMPRESSION: tuple[str, ...] = ("uncompressed", "gzip", "zstd")
TEXT_COMPRESSION_LABELS: dict[str, str] = {"uncompressed": "None", "gzip": "Gzip (.gz)", "zstd": "Zstandard (.zst)"}
PARQUET_COMPRESSION: tuple[str, ...] = ("zstd", "snappy", "lz4", "gzip", "brotli", "uncompressed")
PARQUET_COMPRESSION_LABELS: dict[str, str] = {
    "zstd": "Zstandard (small and fast)",
    "snappy": "Snappy (fastest)",
    "lz4": "LZ4",
    "gzip": "Gzip",
    "brotli": "Brotli (smallest, slow)",
    "uncompressed": "None",
}
ARROW_COMPRESSION: tuple[str, ...] = ("uncompressed", "lz4", "zstd")
ARROW_COMPRESSION_LABELS: dict[str, str] = {"uncompressed": "None", "lz4": "LZ4", "zstd": "Zstandard"}
TABLE_STYLES: dict[str, str] = {
    "none": "",
    "light": "Table Style Light 9",
    "medium": "Table Style Medium 2",
    "dark": "Table Style Dark 9",
}
TABLE_STYLE_LABELS: dict[str, str] = {
    "none": "None",
    "light": "Light table",
    "medium": "Medium table",
    "dark": "Dark table",
}
UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
BLANK_NAME = "(blank)"
CSV_WHEN = ("format", formats.CSV)
EXCEL_WHEN = ("format", formats.EXCEL)
PARQUET_WHEN = ("format", formats.PARQUET)
ARROW_WHEN = ("format", formats.ARROW)
JSON_WHEN = ("format", formats.JSON)
TEXT_WHEN = ("format", (formats.CSV, formats.JSON_LINES))
TABLE_WHEN = ("format", (formats.CSV, formats.EXCEL))
GENERAL = "General"


class OutputData(Tool):
    key = "output"
    label = "Write File"
    category = "Input & Output"
    icon = "output.svg"
    summary = "Write the incoming data to a CSV, Excel, Parquet, JSON, JSON Lines or Arrow file."
    inputs = (Port("in", "Input"),)
    sink_port = "in"
    dynamic = True
    settings = (
        Setting("path", "File", Kind.FILE_SAVE, "", file_filter=formats.WRITE_FILTER),
        Setting("format", "Format", Kind.CHOICE, formats.AUTO, choices=formats.WRITE_FORMATS, labels=formats.FORMAT_LABELS),
        Setting("exists", "If the file already exists", Kind.CHOICE, OVERWRITE, choices=EXISTS_CHOICES, labels=EXISTS_LABELS),
        Setting("split_by", "Write a separate file for each value of (empty = one file)", Kind.COLUMN, "", port="in"),
        Setting("delimiter", "Delimiter", Kind.CHOICE, ",", choices=csv_options.DELIMITERS[1:], labels=csv_options.DELIMITER_LABELS, visible_when=CSV_WHEN),
        Setting("custom_delimiter", "Custom delimiter", Kind.TEXT, "", visible_when=CSV_WHEN, also_when=("delimiter", csv_options.CUSTOM)),
        Setting("header", "First row has column names", Kind.BOOLEAN, True, visible_when=TABLE_WHEN),
        Setting("quote_style", "Put quotes around values", Kind.CHOICE, "necessary", choices=QUOTE_STYLES, labels=QUOTE_STYLE_LABELS, visible_when=CSV_WHEN),
        Setting("encoding", "File encoding", Kind.CHOICE, UTF8, choices=WRITE_ENCODINGS, labels=WRITE_ENCODING_LABELS, visible_when=CSV_WHEN),
        Setting("line_ending", "Line endings", Kind.CHOICE, "lf", choices=tuple(LINE_ENDINGS), labels=LINE_ENDING_LABELS, visible_when=CSV_WHEN),
        Setting("null_text", "Write missing values as", Kind.TEXT, "", visible_when=CSV_WHEN),
        Setting("date_format", "Date format (for example %d/%m/%Y)", Kind.TEXT, "", visible_when=CSV_WHEN),
        Setting("datetime_format", "Date/time format (for example %d/%m/%Y %H:%M)", Kind.TEXT, "", visible_when=CSV_WHEN),
        Setting("time_format", "Time format (for example %H:%M)", Kind.TEXT, "", visible_when=CSV_WHEN),
        Setting("decimal_comma", "Write a comma as the decimal mark", Kind.BOOLEAN, False, visible_when=CSV_WHEN),
        Setting("decimals", "Decimal places for numbers (-1 = as stored)", Kind.INTEGER, -1, minimum=-1, visible_when=TABLE_WHEN),
        Setting("text_compression", "Compression", Kind.CHOICE, "uncompressed", choices=TEXT_COMPRESSION, labels=TEXT_COMPRESSION_LABELS, visible_when=TEXT_WHEN),
        Setting("sheet", "Sheet name", Kind.TEXT, "Sheet1", visible_when=EXCEL_WHEN),
        Setting("table_style", "Format as table", Kind.CHOICE, "none", choices=tuple(TABLE_STYLES), labels=TABLE_STYLE_LABELS, visible_when=EXCEL_WHEN, also_when=("header", True)),
        Setting("autofit", "Fit column widths to the content", Kind.BOOLEAN, False, visible_when=EXCEL_WHEN),
        Setting("freeze_header", "Keep the first row visible when scrolling", Kind.BOOLEAN, False, visible_when=EXCEL_WHEN, also_when=("header", True)),
        Setting("filter_buttons", "Add filter buttons to the first row", Kind.BOOLEAN, True, visible_when=EXCEL_WHEN, also_when=("header", True)),
        Setting("compression", "Compression", Kind.CHOICE, "zstd", choices=PARQUET_COMPRESSION, labels=PARQUET_COMPRESSION_LABELS, visible_when=PARQUET_WHEN),
        Setting("compression_level", "Compression level (0 = default)", Kind.INTEGER, 0, minimum=0, visible_when=PARQUET_WHEN),
        Setting("row_group_size", "Rows per row group (0 = default)", Kind.INTEGER, 0, minimum=0, visible_when=PARQUET_WHEN),
        Setting("arrow_compression", "Compression", Kind.CHOICE, "uncompressed", choices=ARROW_COMPRESSION, labels=ARROW_COMPRESSION_LABELS, visible_when=ARROW_WHEN),
        Setting("pretty", "Indent the JSON so it is easy to read", Kind.BOOLEAN, False, visible_when=JSON_WHEN),
    )

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        path = context.resolve(cls.require(config, "path"))
        kind = formats.detect(path, str(config["format"]))
        if str(config["exists"]) == APPEND and kind not in APPENDABLE:
            raise EngineError("append_unsupported", format=kind)
        split = str(config["split_by"]).strip()
        if split:
            require_columns(inputs.one("in"), [split])
        if kind == formats.CSV:
            separator(config, path)
            codec_of(config)
            if str(config["encoding"]) not in (UTF8, UTF8_BOM) and str(config["text_compression"]) != "uncompressed":
                raise EngineError("unsupported_combination", option="Compression", other="File encoding")
        return {}

    @classmethod
    def sink(cls, config: Config, frame: pl.DataFrame, context: Context) -> dict[str, object]:
        path = context.resolve(str(config["path"]).strip())
        kind = formats.detect(path, str(config["format"]))
        split = str(config["split_by"]).strip()
        if split:
            for key, part in frame.partition_by(split, as_dict=True).items():
                write(split_name(path, safe(key[0])), part, kind, config)
            return {"rows": frame.height, "path": split_name(path, "*")}
        write(path, frame, kind, config)
        return {"rows": frame.height, "path": path}

    @classmethod
    def state(cls, config: Config, context: Context) -> State:
        text = str(config.get("path", "")).strip()
        found = formats.format_of(PurePath(text)) if text else None
        return State({"format": found or ""})


def safe(value: object) -> str:
    text = BLANK_NAME if value is None or str(value) == "" else str(value)
    return UNSAFE.sub("_", text)


def split_name(path: Path, label: str) -> Path:
    return path.with_name(path.stem + "_" + label + path.suffix)


def separator(config: Config, path: Path) -> str:
    chosen = str(config["delimiter"] or ",")
    if chosen == "," and formats.suffix_of(path) == ".tsv":
        return "\t"
    if chosen == csv_options.CUSTOM:
        chosen = str(config["custom_delimiter"])
    chosen = formats.DELIMITERS.get(chosen, chosen)
    if len(chosen) != 1:
        raise EngineError("bad_delimiter", value=chosen)
    return chosen


def codec_of(config: Config) -> str:
    encoding = str(config["encoding"])
    return csv_options.codec_of(UTF8 if encoding == UTF8_BOM else encoding)


def csv_options_of(config: Config, path: Path, header: bool) -> dict[str, object]:
    mark = separator(config, path)
    decimal_comma = bool(config["decimal_comma"])
    if decimal_comma and mark == ",":
        raise EngineError("decimal_comma_delimiter")
    decimals = int(config["decimals"])
    return {
        "separator": mark,
        "include_header": header,
        "quote_style": str(config["quote_style"]),
        "line_terminator": LINE_ENDINGS.get(str(config["line_ending"]), "\n"),
        "null_value": str(config["null_text"]) or None,
        "date_format": str(config["date_format"]) or None,
        "datetime_format": str(config["datetime_format"]) or None,
        "time_format": str(config["time_format"]) or None,
        "decimal_comma": decimal_comma,
        "float_precision": decimals if decimals >= 0 else None,
    }


def write_csv(frame: pl.DataFrame, target: Path, config: Config, final: Path, append: bool) -> None:
    started = append and target.exists() and target.stat().st_size > 0
    options = csv_options_of(config, final, bool(config["header"]) and not started)
    encoding = str(config["encoding"])
    compression = str(config["text_compression"])
    if encoding in (UTF8, UTF8_BOM):
        if append:
            with target.open("ab") as handle:
                frame.write_csv(handle, include_bom=encoding == UTF8_BOM and not started, **options)
            return
        frame.write_csv(target, include_bom=encoding == UTF8_BOM, compression=compression, check_extension=False, **options)
        return
    try:
        data = frame.write_csv(**options).encode(codec_of(config))
    except UnicodeEncodeError as error:
        raise EngineError("encode_failed", encoding=encoding, text=str(error)) from error
    with target.open("ab" if append else "wb") as handle:
        handle.write(data)


def number_format(decimals: int) -> str:
    if decimals < 0:
        return GENERAL
    return "0." + "0" * decimals if decimals > 0 else "0"


def write_excel(frame: pl.DataFrame, target: Path, config: Config) -> None:
    header = bool(config["header"])
    decimals = int(config["decimals"])
    style = TABLE_STYLES.get(str(config["table_style"]), "") if header else ""
    frame.write_excel(
        target,
        worksheet=str(config["sheet"]).strip() or "Sheet1",
        include_header=header,
        autofit=bool(config["autofit"]),
        autofilter=bool(config["filter_buttons"]) and header and not style,
        freeze_panes=(1, 0) if bool(config["freeze_header"]) and header else None,
        table_style=style or None,
        header_format={"bold": True} if header else None,
        dtype_formats={pl.Float32: number_format(decimals), pl.Float64: number_format(decimals)},
    )


def write_json(frame: pl.DataFrame, target: Path, config: Config) -> None:
    if not bool(config["pretty"]):
        frame.write_json(target)
        return
    text = json.dumps(json.loads(frame.write_json()), indent=2, ensure_ascii=False)
    target.write_text(text, encoding="utf-8")


def write_parquet(frame: pl.DataFrame, target: Path, config: Config) -> None:
    level = int(config["compression_level"])
    group = int(config["row_group_size"])
    frame.write_parquet(
        target,
        compression=str(config["compression"]),
        compression_level=level or None,
        row_group_size=group or None,
    )


def write_lines(frame: pl.DataFrame, target: Path, config: Config, append: bool) -> None:
    if append:
        with target.open("ab") as handle:
            frame.write_ndjson(handle)
        return
    frame.write_ndjson(target, compression=str(config["text_compression"]), check_extension=False)


def write_as(frame: pl.DataFrame, target: Path, kind: str, config: Config, final: Path, append: bool) -> None:
    match kind:
        case formats.CSV:
            write_csv(frame, target, config, final, append)
        case formats.PARQUET:
            write_parquet(frame, target, config)
        case formats.JSON_LINES:
            write_lines(frame, target, config, append)
        case formats.JSON:
            write_json(frame, target, config)
        case formats.ARROW:
            frame.write_ipc(target, compression=str(config["arrow_compression"]))
        case formats.EXCEL:
            write_excel(frame, target, config)
        case other:
            raise EngineError("unknown_format", path=final, format=other)


def write(final: Path, frame: pl.DataFrame, kind: str, config: Config) -> None:
    mode = str(config["exists"])
    present = final.exists()
    if present and mode == FAIL:
        raise EngineError("file_exists", path=final)
    append = present and mode == APPEND and kind in APPENDABLE
    try:
        final.parent.mkdir(parents=True, exist_ok=True)
        if append:
            write_as(frame, final, kind, config, final, True)
            return
        part = final.with_name(final.name + ".part")
        try:
            write_as(frame, part, kind, config, final, False)
            part.replace(final)
        finally:
            part.unlink(missing_ok=True)
    except (OSError, XlsxWriterException, pl.exceptions.PolarsError) as error:
        raise EngineError("write_failed", path=final, text=str(error)) from error
