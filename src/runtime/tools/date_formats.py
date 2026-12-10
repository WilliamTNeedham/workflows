# docs/tools/date_formats.md
import re

import polars as pl

AUTO = "Automatic"
DAY_FIRST = "Day first (31/12/2024)"
MONTH_FIRST = "Month first (12/31/2024)"
YEAR_FIRST = "Year first (2024-12-31)"
LONG = "Long (31 December 2024)"
CUSTOM = "Custom format"
STYLES: tuple[str, ...] = (AUTO, DAY_FIRST, MONTH_FIRST, YEAR_FIRST, LONG, CUSTOM)
ORDERS: tuple[str, ...] = (AUTO, DAY_FIRST, MONTH_FIRST, YEAR_FIRST)

DATE_READ: dict[str, tuple[str, ...]] = {
    DAY_FIRST: ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"),
    MONTH_FIRST: ("%m/%d/%Y", "%m-%d-%Y"),
    YEAR_FIRST: ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y%m%d"),
    LONG: ("%d %B %Y", "%B %d, %Y", "%d %b %Y", "%b %d, %Y", "%A, %B %d, %Y"),
}
DATE_WRITE: dict[str, str] = {DAY_FIRST: "%d/%m/%Y", MONTH_FIRST: "%m/%d/%Y", YEAR_FIRST: "%Y-%m-%d", LONG: "%d %B %Y"}
TIME_SUFFIXES: tuple[str, ...] = (" %H:%M:%S%.f", " %H:%M:%S", " %H:%M", "T%H:%M:%S%.f", "T%H:%M:%S", " %I:%M:%S %p", " %I:%M %p")
TIME_READ: tuple[str, ...] = ("%H:%M:%S%.f", "%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p")
TOKENS = re.compile(r"yyyy|yy|MMMM|MMM|MM|M|dddd|ddd|dd|d|HH|H|hh|h|mm|m|ss|s|fff|tt")
PADDED: dict[str, str] = {
    "yyyy": "%Y",
    "yy": "%y",
    "MMMM": "%B",
    "MMM": "%b",
    "MM": "%m",
    "dddd": "%A",
    "ddd": "%a",
    "dd": "%d",
    "HH": "%H",
    "hh": "%I",
    "mm": "%M",
    "ss": "%S",
    "fff": "%3f",
    "tt": "%p",
}
PLAIN: dict[str, str] = {"M": "%-m", "d": "%-d", "H": "%-H", "h": "%-I", "m": "%-M", "s": "%-S"}
EPOCH_DAYS = "1899-12-30"


def to_strftime(pattern: str, writing: bool) -> str:
    if "%" in pattern:
        return pattern
    out: list[str] = []
    literal = False
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if char == "'":
            literal = not literal
            index += 1
            continue
        found = None if literal else TOKENS.match(pattern, index)
        if found is None:
            out.append(char)
            index += 1
            continue
        token = found.group()
        out.append(PADDED.get(token) or (PLAIN[token] if writing else PADDED.get({"M": "MM", "d": "dd", "H": "HH", "h": "hh", "m": "mm", "s": "ss"}[token], "")))
        index = found.end()
    return "".join(out)


def read_date(text: pl.Expr, order: str) -> pl.Expr:
    if order == AUTO or order not in DATE_READ:
        return text.str.to_date(strict=False)
    formats = DATE_READ[order] if order in (YEAR_FIRST, LONG) else (*DATE_READ[order], *DATE_READ[YEAR_FIRST])
    return pl.coalesce([text.str.to_date(pattern, strict=False) for pattern in formats])


def read_datetime(text: pl.Expr, order: str) -> pl.Expr:
    if order == AUTO or order not in DATE_READ:
        return text.str.to_datetime(time_unit="us", strict=False)
    dates = DATE_READ[order] if order in (YEAR_FIRST, LONG) else (*DATE_READ[order], *DATE_READ[YEAR_FIRST])
    patterns = [date + suffix for date in dates for suffix in TIME_SUFFIXES]
    return pl.coalesce([text.str.to_datetime(pattern, time_unit="us", strict=False) for pattern in patterns])


def read_time(text: pl.Expr) -> pl.Expr:
    return pl.coalesce([text.str.to_time(pattern, strict=False) for pattern in TIME_READ])
