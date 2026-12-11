# docs/ui/transforms.md
import re
from dataclasses import dataclass
from enum import StrEnum

import polars as pl
from PySide6.QtWidgets import QInputDialog, QWidget

from workflow.formula.lexer import field_reference, text_literal

FIELD_MARK = "{field}"
ARG_MARK = "{arg}"
MARKS = re.compile(re.escape(FIELD_MARK) + "|" + re.escape(ARG_MARK))
DEFAULT_SEPARATOR = ", "
DIGITS_RANGE = (-15, 15)
TEXT = "Text"
NUMBER = "Number"
DATE = "Date"
DATETIME = "Date/Time"
TIME = "Time"
DURATION = "Duration"
BOOLEAN = "True/False"
RECORD = "Record"
LIST = "List"


class Ask(StrEnum):
    NONE = "none"
    DIGITS = "digits"
    SEPARATOR = "separator"


@dataclass(frozen=True, slots=True)
class Transform:
    label: str
    template: str
    ask: Ask = Ask.NONE


DATE_TRANSFORMS = (
    Transform("Year", "Year({field})"),
    Transform("Month", "Month({field})"),
    Transform("Day", "Day({field})"),
    Transform("Quarter", "Quarter({field})"),
    Transform("Week of year", "WeekOfYear({field})"),
    Transform("Day of week", "Weekday({field})"),
    Transform("Day name", "DayName({field})"),
    Transform("Month name", "MonthName({field})"),
    Transform("Start of month", "StartOfMonth({field})"),
    Transform("End of month", "EndOfMonth({field})"),
)

TRANSFORMS: dict[str, tuple[Transform, ...]] = {
    TEXT: (
        Transform("lowercase", "Lower({field})"),
        Transform("UPPERCASE", "Upper({field})"),
        Transform("Capitalize each word", "Title({field})"),
        Transform("Trim", "Trim({field})"),
        Transform("Clean", "Clean({field})"),
        Transform("Length", "Length({field})"),
    ),
    NUMBER: (
        Transform("Round…", "Round({field}, {arg})", Ask.DIGITS),
        Transform("Round up", "Ceil({field})"),
        Transform("Round down", "Floor({field})"),
        Transform("Absolute value", "Abs({field})"),
        Transform("Square root", "Sqrt({field})"),
    ),
    DATE: DATE_TRANSFORMS,
    DATETIME: (
        Transform("Date only", "DateOnly({field})"),
        Transform("Time only", "TimeOnly({field})"),
        Transform("Hour", "Hour({field})"),
        Transform("Minute", "Minute({field})"),
    )
    + DATE_TRANSFORMS,
    TIME: (
        Transform("Hour", "Hour({field})"),
        Transform("Minute", "Minute({field})"),
        Transform("Second", "Second({field})"),
    ),
    DURATION: (
        Transform("Total days", "TotalDays({field})"),
        Transform("Total hours", "TotalHours({field})"),
        Transform("Total minutes", "TotalMinutes({field})"),
        Transform("Total seconds", "TotalSeconds({field})"),
    ),
    BOOLEAN: (Transform("Invert", "Not({field})"), Transform("To text", "ToString({field})")),
    RECORD: (Transform("To JSON text", "JsonEncode({field})"),),
    LIST: (
        Transform("Extract values…", "ListJoin({field}, {arg})", Ask.SEPARATOR),
        Transform("Count items", "ListLength({field})"),
    ),
}


def group_of(dtype: pl.DataType) -> str:
    base = dtype.base_type()
    if base == pl.String:
        return TEXT
    if base == pl.Struct:
        return RECORD
    if base == pl.List or base == pl.Array:
        return LIST
    if base == pl.Date:
        return DATE
    if base == pl.Datetime:
        return DATETIME
    if base == pl.Time:
        return TIME
    if base == pl.Duration:
        return DURATION
    if base == pl.Boolean:
        return BOOLEAN
    if dtype.is_numeric():
        return NUMBER
    return ""


def accepts_text_tools(dtype: pl.DataType) -> bool:
    return group_of(dtype) not in (RECORD, LIST) and dtype.base_type() != pl.Binary


def expression(transform: Transform, field: str, arg: str = "") -> str:
    return MARKS.sub(lambda mark: field_reference(field) if mark.group() == FIELD_MARK else arg, transform.template)


def ask_argument(parent: QWidget, transform: Transform) -> str | None:
    title = transform.label.rstrip("…")
    if transform.ask is Ask.DIGITS:
        digits, accepted = QInputDialog.getInt(parent, title, "Decimal places", 0, *DIGITS_RANGE)
        return str(digits) if accepted else None
    if transform.ask is Ask.SEPARATOR:
        text, accepted = QInputDialog.getText(parent, title, "Separator", text=DEFAULT_SEPARATOR)
        return text_literal(text) if accepted else None
    return ""
