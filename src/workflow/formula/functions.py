# docs/formula/functions.md
from collections.abc import Callable
from dataclasses import dataclass
import math
from datetime import date, datetime

import polars as pl

from workflow.engine.messages import EngineError

MANY = 255


@dataclass(frozen=True, slots=True)
class Argument:
    expr: pl.Expr
    function: str
    index: int
    literal: object = None
    is_literal: bool = False

    def value(self) -> object:
        if not self.is_literal:
            raise EngineError("formula_literal_required", function=self.function, argument=self.index + 1)
        return self.literal

    def integer(self) -> int:
        found = self.value()
        try:
            return int(found)
        except (TypeError, ValueError):
            raise EngineError("formula_whole_number_required", function=self.function, argument=self.index + 1) from None

    def text(self) -> str:
        return str(self.value())


Build = Callable[[list[Argument]], pl.Expr]


@dataclass(frozen=True, slots=True)
class Function:
    name: str
    minimum: int
    maximum: int
    build: Build
    category: str


OFFSET_UNITS: dict[str, str] = {
    "year": "y",
    "years": "y",
    "month": "mo",
    "months": "mo",
    "week": "w",
    "weeks": "w",
    "day": "d",
    "days": "d",
    "hour": "h",
    "hours": "h",
    "minute": "m",
    "minutes": "m",
    "second": "s",
    "seconds": "s",
}

DIFFERENCE_UNITS: dict[str, Callable[[pl.Expr], pl.Expr]] = {
    "weeks": lambda d: d.dt.total_days() / 7,
    "days": lambda d: d.dt.total_days(),
    "hours": lambda d: d.dt.total_hours(),
    "minutes": lambda d: d.dt.total_minutes(),
    "seconds": lambda d: d.dt.total_seconds(),
}


MICROSECONDS: dict[str, float] = {"days": 86_400e6, "hours": 3_600e6, "minutes": 60e6, "seconds": 1e6}


def total(a: list[Argument], unit_name: str) -> pl.Expr:
    return a[0].expr.dt.total_microseconds() / MICROSECONDS[unit_name]


def unit(argument: Argument, units: dict[str, object]) -> object:
    name = argument.text().lower()
    found = units.get(name) or units.get(name + "s")
    if found is None:
        raise EngineError("formula_unknown_unit", unit=argument.text())
    return found


def date_add(a: list[Argument]) -> pl.Expr:
    code = unit(a[2], OFFSET_UNITS)
    offset = pl.concat_str([a[1].expr.cast(pl.Int64).cast(pl.String), pl.lit(code)])
    return a[0].expr.dt.offset_by(offset)


def date_diff(a: list[Argument]) -> pl.Expr:
    measure = unit(a[2], DIFFERENCE_UNITS) if len(a) > 2 else DIFFERENCE_UNITS["days"]
    return measure(a[1].expr - a[0].expr)


def date_trunc(a: list[Argument]) -> pl.Expr:
    return a[0].expr.dt.truncate("1" + unit(a[1], OFFSET_UNITS))


def regex_match(a: list[Argument]) -> pl.Expr:
    return a[0].expr.str.contains("^(?:" + a[1].text() + ")$")


def is_empty(a: list[Argument]) -> pl.Expr:
    return a[0].expr.cast(pl.String).fill_null("") == ""


def pad(a: list[Argument], left: bool) -> pl.Expr:
    fill = a[2].text() if len(a) > 2 else " "
    if left:
        return a[0].expr.cast(pl.String).str.pad_start(a[1].integer(), fill[:1] or " ")
    return a[0].expr.cast(pl.String).str.pad_end(a[1].integer(), fill[:1] or " ")


def to_string(a: list[Argument]) -> pl.Expr:
    if len(a) > 1:
        return a[0].expr.round(a[1].integer()).cast(pl.String)
    return a[0].expr.cast(pl.String)


def to_date(a: list[Argument]) -> pl.Expr:
    text = a[0].expr.cast(pl.String)
    return text.str.to_date(a[1].text() if len(a) > 1 else None, strict=False)


def to_datetime(a: list[Argument]) -> pl.Expr:
    text = a[0].expr.cast(pl.String)
    return text.str.to_datetime(a[1].text() if len(a) > 1 else None, strict=False)


def find(a: list[Argument]) -> pl.Expr:
    return a[0].expr.str.find(a[1].expr, literal=True).fill_null(-1)


def contains(a: list[Argument]) -> pl.Expr:
    if len(a) > 2 and a[2].value():
        return a[0].expr.str.to_lowercase().str.contains(a[1].expr.str.to_lowercase(), literal=True)
    return a[0].expr.str.contains(a[1].expr, literal=True)


CONTROL_CHARACTERS = r"[\x00-\x1f\x7f]"
JSON_WRAP_START = '{"v":'
JSON_WRAP_END = "}"
TRUE_WORDS = ("true", "yes", "1", "1.0")
FALSE_WORDS = ("false", "no", "0", "0.0")


def text_before(text: pl.Expr, delimiter: pl.Expr) -> pl.Expr:
    parts = text.cast(pl.String).str.split(delimiter)
    return pl.when(parts.list.len() > 1).then(parts.list.first())


def text_after(text: pl.Expr, delimiter: pl.Expr) -> pl.Expr:
    parts = text.cast(pl.String).str.split(delimiter)
    return pl.when(parts.list.len() > 1).then(parts.list.slice(1).list.join(delimiter))


def text_between(a: list[Argument]) -> pl.Expr:
    return text_before(text_after(a[0].expr, a[1].expr), a[2].expr)


def make_date(a: list[Argument]) -> pl.Expr:
    year = a[0].expr.cast(pl.Int64).cast(pl.String).str.pad_start(4, "0")
    month = a[1].expr.cast(pl.Int64).cast(pl.String).str.pad_start(2, "0")
    day = a[2].expr.cast(pl.Int64).cast(pl.String).str.pad_start(2, "0")
    return pl.concat_str([year, month, day], separator="-").str.to_date("%Y-%m-%d", strict=False)


def end_of_year(a: list[Argument]) -> pl.Expr:
    return a[0].expr.dt.truncate("1y").dt.offset_by("1y").dt.offset_by("-1d")


def to_boolean(a: list[Argument]) -> pl.Expr:
    lowered = a[0].expr.cast(pl.String).str.strip_chars().str.to_lowercase()
    return pl.when(lowered.is_in(TRUE_WORDS)).then(True).when(lowered.is_in(FALSE_WORDS)).then(False)


def json_path(a: list[Argument]) -> str:
    path = a[1].text().strip()
    if path.startswith("$"):
        return path
    return "$." + path if path and not path.startswith("[") else "$" + path


def json_encode(a: list[Argument]) -> pl.Expr:
    wrapped = pl.struct(a[0].expr.alias("v")).struct.json_encode()
    return wrapped.str.strip_prefix(JSON_WRAP_START).str.strip_suffix(JSON_WRAP_END)


def list_join(a: list[Argument]) -> pl.Expr:
    return a[0].expr.list.eval(pl.element().cast(pl.String)).list.join(a[1].expr)


SPECS: tuple[tuple[str, int, int, str, Build], ...] = (
    ("Contains", 2, 3, "Text", contains),
    ("StartsWith", 2, 2, "Text", lambda a: a[0].expr.str.starts_with(a[1].expr)),
    ("EndsWith", 2, 2, "Text", lambda a: a[0].expr.str.ends_with(a[1].expr)),
    ("Left", 2, 2, "Text", lambda a: a[0].expr.str.head(a[1].expr)),
    ("Right", 2, 2, "Text", lambda a: a[0].expr.str.tail(a[1].expr)),
    ("Substring", 2, 3, "Text", lambda a: a[0].expr.str.slice(a[1].expr, a[2].expr if len(a) > 2 else None)),
    ("Length", 1, 1, "Text", lambda a: a[0].expr.str.len_chars()),
    ("Upper", 1, 1, "Text", lambda a: a[0].expr.str.to_uppercase()),
    ("Lower", 1, 1, "Text", lambda a: a[0].expr.str.to_lowercase()),
    ("Title", 1, 1, "Text", lambda a: a[0].expr.str.to_titlecase()),
    ("Trim", 1, 1, "Text", lambda a: a[0].expr.str.strip_chars()),
    ("TrimLeft", 1, 1, "Text", lambda a: a[0].expr.str.strip_chars_start()),
    ("TrimRight", 1, 1, "Text", lambda a: a[0].expr.str.strip_chars_end()),
    ("Replace", 3, 3, "Text", lambda a: a[0].expr.str.replace_all(a[1].expr, a[2].expr, literal=True)),
    ("Find", 2, 2, "Text", find),
    ("Concat", 1, MANY, "Text", lambda a: pl.concat_str([x.expr.cast(pl.String) for x in a], ignore_nulls=True)),
    ("PadLeft", 2, 3, "Text", lambda a: pad(a, True)),
    ("PadRight", 2, 3, "Text", lambda a: pad(a, False)),
    ("Reverse", 1, 1, "Text", lambda a: a[0].expr.str.reverse()),
    ("RegexMatch", 2, 2, "Text", regex_match),
    ("RegexContains", 2, 2, "Text", lambda a: a[0].expr.str.contains(a[1].expr)),
    ("RegexReplace", 3, 3, "Text", lambda a: a[0].expr.str.replace_all(a[1].expr, a[2].expr)),
    ("Clean", 1, 1, "Text", lambda a: a[0].expr.cast(pl.String).str.replace_all(CONTROL_CHARACTERS, "")),
    ("TextBefore", 2, 2, "Text", lambda a: text_before(a[0].expr, a[1].expr)),
    ("TextAfter", 2, 2, "Text", lambda a: text_after(a[0].expr, a[1].expr)),
    ("TextBetween", 3, 3, "Text", text_between),
    ("Split", 2, 2, "Text", lambda a: a[0].expr.cast(pl.String).str.split(a[1].expr)),
    ("CountMatches", 2, 2, "Text", lambda a: a[0].expr.cast(pl.String).str.count_matches(a[1].expr)),
    ("RegexExtract", 2, 3, "Text", lambda a: a[0].expr.str.extract(a[1].expr, a[2].integer() if len(a) > 2 else 0)),
    ("ToNumber", 1, 1, "Conversion", lambda a: a[0].expr.cast(pl.Float64, strict=False)),
    ("ToInteger", 1, 1, "Conversion", lambda a: a[0].expr.cast(pl.Int64, strict=False)),
    ("ToString", 1, 2, "Conversion", to_string),
    ("ToBoolean", 1, 1, "Conversion", to_boolean),
    ("ToDate", 1, 2, "Conversion", to_date),
    ("ToDateTime", 1, 2, "Conversion", to_datetime),
    ("IsNull", 1, 1, "Logic", lambda a: a[0].expr.is_null()),
    ("IsEmpty", 1, 1, "Logic", is_empty),
    ("IfNull", 2, 2, "Logic", lambda a: pl.coalesce(a[0].expr, a[1].expr)),
    ("Coalesce", 1, MANY, "Logic", lambda a: pl.coalesce([x.expr for x in a])),
    ("Null", 0, 0, "Logic", lambda a: pl.lit(None)),
    ("IIF", 3, 3, "Logic", lambda a: pl.when(a[0].expr).then(a[1].expr).otherwise(a[2].expr)),
    ("In", 2, MANY, "Logic", lambda a: pl.any_horizontal([a[0].expr == x.expr for x in a[1:]])),
    ("Between", 3, 3, "Logic", lambda a: a[0].expr.is_between(a[1].expr, a[2].expr)),
    ("Abs", 1, 1, "Math", lambda a: a[0].expr.abs()),
    ("Round", 1, 2, "Math", lambda a: a[0].expr.round(a[1].integer() if len(a) > 1 else 0)),
    ("Ceil", 1, 1, "Math", lambda a: a[0].expr.ceil()),
    ("Floor", 1, 1, "Math", lambda a: a[0].expr.floor()),
    ("Sqrt", 1, 1, "Math", lambda a: a[0].expr.sqrt()),
    ("Pow", 2, 2, "Math", lambda a: a[0].expr.pow(a[1].expr)),
    ("Ln", 1, 1, "Math", lambda a: a[0].expr.log()),
    ("Log10", 1, 1, "Math", lambda a: a[0].expr.log10()),
    ("Exp", 1, 1, "Math", lambda a: a[0].expr.exp()),
    ("Sign", 1, 1, "Math", lambda a: a[0].expr.sign()),
    ("Log", 1, 2, "Math", lambda a: a[0].expr.log(a[1].expr if len(a) > 1 else math.e)),
    ("Pi", 0, 0, "Math", lambda a: pl.lit(math.pi)),
    ("Trunc", 1, 1, "Math", lambda a: a[0].expr.truncate()),
    ("Clip", 3, 3, "Math", lambda a: a[0].expr.clip(a[1].expr, a[2].expr)),
    ("IsEven", 1, 1, "Math", lambda a: a[0].expr % 2 == 0),
    ("IsOdd", 1, 1, "Math", lambda a: a[0].expr % 2 != 0),
    ("Mod", 2, 2, "Math", lambda a: a[0].expr % a[1].expr),
    ("Min", 1, MANY, "Math", lambda a: pl.min_horizontal([x.expr for x in a])),
    ("Max", 1, MANY, "Math", lambda a: pl.max_horizontal([x.expr for x in a])),
    ("Now", 0, 0, "Date", lambda a: pl.lit(datetime.now())),
    ("Today", 0, 0, "Date", lambda a: pl.lit(date.today())),
    ("Year", 1, 1, "Date", lambda a: a[0].expr.dt.year()),
    ("Month", 1, 1, "Date", lambda a: a[0].expr.dt.month()),
    ("Day", 1, 1, "Date", lambda a: a[0].expr.dt.day()),
    ("Hour", 1, 1, "Date", lambda a: a[0].expr.dt.hour()),
    ("Minute", 1, 1, "Date", lambda a: a[0].expr.dt.minute()),
    ("Second", 1, 1, "Date", lambda a: a[0].expr.dt.second()),
    ("DateOnly", 1, 1, "Date", lambda a: a[0].expr.dt.date()),
    ("TimeOnly", 1, 1, "Date", lambda a: a[0].expr.dt.time()),
    ("TotalDays", 1, 1, "Date", lambda a: total(a, "days")),
    ("TotalHours", 1, 1, "Date", lambda a: total(a, "hours")),
    ("TotalMinutes", 1, 1, "Date", lambda a: total(a, "minutes")),
    ("TotalSeconds", 1, 1, "Date", lambda a: total(a, "seconds")),
    ("Weekday", 1, 1, "Date", lambda a: a[0].expr.dt.weekday()),
    ("Quarter", 1, 1, "Date", lambda a: a[0].expr.dt.quarter()),
    ("DayOfYear", 1, 1, "Date", lambda a: a[0].expr.dt.ordinal_day()),
    ("WeekOfYear", 1, 1, "Date", lambda a: a[0].expr.dt.week()),
    ("DayName", 1, 1, "Date", lambda a: a[0].expr.dt.to_string("%A")),
    ("MonthName", 1, 1, "Date", lambda a: a[0].expr.dt.to_string("%B")),
    ("StartOfMonth", 1, 1, "Date", lambda a: a[0].expr.dt.month_start()),
    ("EndOfMonth", 1, 1, "Date", lambda a: a[0].expr.dt.month_end()),
    ("StartOfYear", 1, 1, "Date", lambda a: a[0].expr.dt.truncate("1y")),
    ("EndOfYear", 1, 1, "Date", end_of_year),
    ("IsWeekend", 1, 1, "Date", lambda a: a[0].expr.dt.weekday() >= 6),
    ("DaysInMonth", 1, 1, "Date", lambda a: a[0].expr.dt.days_in_month()),
    ("MakeDate", 3, 3, "Date", make_date),
    ("DateAdd", 3, 3, "Date", date_add),
    ("DateDiff", 2, 3, "Date", date_diff),
    ("DateTrunc", 2, 2, "Date", date_trunc),
    ("DateFormat", 2, 2, "Date", lambda a: a[0].expr.dt.to_string(a[1].text())),
    ("DateParse", 2, 2, "Date", lambda a: a[0].expr.cast(pl.String).str.to_datetime(a[1].text(), strict=False)),
    ("JsonGet", 2, 2, "JSON", lambda a: a[0].expr.cast(pl.String).str.json_path_match(json_path(a))),
    ("JsonEncode", 1, 1, "JSON", json_encode),
    ("Field", 2, 2, "Record", lambda a: a[0].expr.struct.field(a[1].text())),
    ("ListLength", 1, 1, "List", lambda a: a[0].expr.list.len()),
    ("ListGet", 2, 2, "List", lambda a: a[0].expr.list.get(a[1].expr, null_on_oob=True)),
    ("ListFirst", 1, 1, "List", lambda a: a[0].expr.list.first()),
    ("ListLast", 1, 1, "List", lambda a: a[0].expr.list.last()),
    ("ListJoin", 2, 2, "List", list_join),
    ("ListContains", 2, 2, "List", lambda a: a[0].expr.list.contains(a[1].expr)),
    ("ListSum", 1, 1, "List", lambda a: a[0].expr.list.sum()),
    ("ListMin", 1, 1, "List", lambda a: a[0].expr.list.min()),
    ("ListMax", 1, 1, "List", lambda a: a[0].expr.list.max()),
    ("ListMean", 1, 1, "List", lambda a: a[0].expr.list.mean()),
    ("ListSort", 1, 1, "List", lambda a: a[0].expr.list.sort()),
    ("ListUnique", 1, 1, "List", lambda a: a[0].expr.list.unique(maintain_order=True)),
)

FUNCTIONS: dict[str, Function] = {
    name.lower(): Function(name, minimum, maximum, build, category)
    for name, minimum, maximum, category, build in SPECS
}

FUNCTION_NAMES: tuple[str, ...] = tuple(sorted(function.name for function in FUNCTIONS.values()))
