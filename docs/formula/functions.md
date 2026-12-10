# Function library (`formula/functions.py`)

`SPECS` lists every function as `(Name, min args, max args, category, builder)`. `FUNCTIONS` indexes it by lower-cased name, and `FUNCTION_NAMES` is the sorted display list used by the expression editor. A builder receives a list of `Argument`s and returns a `pl.Expr`.

`Argument` carries `expr` (the compiled argument) and, when the argument was written as a literal, its raw value. `value()`, `integer()` and `text()` return that raw value, or raise `formula_literal_required` when the argument was a field or an expression. `integer()` raises `formula_whole_number_required` when the fixed value is not a whole number, e.g. `PadLeft([x], 'day')`. Use them only where Polars needs a fixed value (digits, formats, units, regex anchoring).

## Reference

Positions and lengths count from 0.

**Text**

| Function | Result |
|---|---|
| `Contains(s, part[, ignore_case])` | true if `part` occurs in `s` |
| `StartsWith(s, p)`, `EndsWith(s, p)` | prefix / suffix test |
| `Left(s, n)`, `Right(s, n)` | first / last `n` characters |
| `Substring(s, start[, length])` | slice |
| `Length(s)` | character count |
| `Upper`, `Lower`, `Title` | case |
| `Trim`, `TrimLeft`, `TrimRight` | strip whitespace |
| `Replace(s, find, with)` | replace every literal occurrence |
| `Find(s, part)` | position of `part`, or −1 |
| `Concat(a, b, …)` | joins values as text, skipping nulls |
| `PadLeft(s, width[, char])`, `PadRight` | pad to `width` (width and char fixed) |
| `Reverse(s)` | reversed text |
| `RegexMatch(s, pattern)` | the whole text matches (pattern fixed) |
| `RegexContains(s, pattern)` | the pattern occurs anywhere |
| `RegexReplace(s, pattern, with)` | regex replace-all (`$1` for groups) |
| `RegexExtract(s, pattern[, group])` | the captured group (group fixed, default 0) |
| `Clean(s)` | removes control characters (tabs, line breaks, NUL…) |
| `TextBefore(s, delim)`, `TextAfter(s, delim)` | the text before / after the **first** delimiter; null when the delimiter isn't there |
| `TextBetween(s, start, end)` | the text after the first `start` and before the next `end`; null when either is missing |
| `Split(s, delim)` | a list of the pieces (use [Expand List](../tools/explode.md) for rows, or `ListGet`) |
| `CountMatches(s, pattern)` | how many times the regex pattern matches |

**Conversion**: `ToNumber(x)` (Float64), `ToInteger(x)`, `ToString(x[, decimals])`, `ToBoolean(x)` (`true/yes/1` and `false/no/0`, any case; anything else is null), `ToDate(x[, format])`, `ToDateTime(x[, format])`. Formats use strftime codes (`%Y-%m-%d`). Values that fail to convert become null.

**Logic**: negation is the `NOT` keyword or `!` (`NOT [flag]`, `Not([flag])`; a null stays null), see [the syntax table](README.md). `IsNull(x)`, `IsEmpty(x)` (null or `""`), `IfNull(x, fallback)`, `Coalesce(a, b, …)`, `Null()`, `IIF(cond, then, else)`, `In(x, a, b, …)`, `Between(x, low, high)` (inclusive).

**Math**: `Abs`, `Round(x[, digits])`, `Ceil`, `Floor`, `Sqrt`, `Pow(x, y)`, `Ln`, `Log10`, `Exp`, `Sign`, `Trunc(x)` (drop the decimals, towards zero), `Log(x[, base])` (natural log without a base), `Pi()`, `Clip(x, low, high)`, `IsEven(x)`, `IsOdd(x)`, `Mod(x, y)`, `Min(a, b, …)`, `Max(a, b, …)`. Min and Max work across their arguments within one row.

**Date**

| Function | Result |
|---|---|
| `Now()`, `Today()` | the time when the workflow is planned |
| `Year`, `Month`, `Day`, `Quarter` | date parts (date or datetime) |
| `Hour`, `Minute`, `Second` | time parts of a datetime or a time |
| `DateOnly(dt)`, `TimeOnly(dt)` | the date, or the time of day, of a datetime |
| `TotalDays(d)`, `TotalHours(d)`, `TotalMinutes(d)`, `TotalSeconds(d)` | a duration (a difference of two datetimes) as a decimal number of that unit, e.g. 1 day 12 hours is 1.5 days or 36.0 hours |
| `Weekday(d)` | 1 = Monday … 7 = Sunday |
| `DayOfYear(d)`, `WeekOfYear(d)` | 1–366, and the ISO week number 1–53 |
| `DayName(d)`, `MonthName(d)` | English names, e.g. `Saturday`, `February` |
| `StartOfMonth(d)`, `EndOfMonth(d)`, `StartOfYear(d)`, `EndOfYear(d)` | first / last day of the month or year (the time of a datetime is kept for month ends and reset for year ends) |
| `IsWeekend(d)` | true for Saturday and Sunday |
| `DaysInMonth(d)` | 28–31 |
| `MakeDate(y, m, d)` | a date from three numbers; null when it doesn't exist (`MakeDate(2024, 2, 30)`) |
| `DateAdd(d, n, unit)` | add `n` units: years, months, weeks, days, hours, minutes, seconds (singular or plural). Month ends clamp, e.g. 31 Jan + 1 month = 29 Feb in a leap year. |
| `DateDiff(start, end[, unit])` | `end − start` in weeks, days (default), hours, minutes or seconds |
| `DateTrunc(d, unit)` | round down to the start of the unit |
| `DateFormat(d, format)` | text, e.g. `DateFormat([d], '%Y-%m')` |
| `DateParse(s, format)` | datetime from text |

**JSON**

| Function | Result |
|---|---|
| `JsonGet(text, path)` | the value at `path` inside JSON text, as text. `path` is fixed and may be `a.b`, `a.b[0]` or `$.a.b`. A nested object or list comes back as JSON text. Null when the path or the JSON is missing or invalid. |
| `JsonEncode(x)` | any value as JSON text: `JsonEncode([tags])` gives `["a","b"]`, text gets quotes, a null gives `null` |

**Record**: `Field(record, 'key')` reads one key of a record (struct) field. The key is fixed and a missing key is an error.

**List** (a list field comes from Parse JSON, `Split`, or Group By). Positions count from 0 and negative ones from the end.

| Function | Result |
|---|---|
| `ListLength(l)` | number of items |
| `ListGet(l, i)` | item `i`, or null when out of range |
| `ListFirst(l)`, `ListLast(l)` | first / last item (null when empty) |
| `ListJoin(l, sep)` | the items as text joined with `sep` |
| `ListContains(l, x)` | true if `x` is an item |
| `ListSum`, `ListMin`, `ListMax`, `ListMean` | aggregate over the items of each row |
| `ListSort(l)`, `ListUnique(l)` | sorted items, and distinct items in first-seen order |

A null list gives null from every list function.

Arguments marked "fixed" must be written as literals.
