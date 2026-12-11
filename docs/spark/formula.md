# formula.py

Translates a Workflow formula ([formula/](../formula/README.md)) into one PySpark Column expression ([expr.md](expr.md)).

```python
translate(source, schema, resolve=None, typing=None) -> Expr
```

- `source` is the formula text. It is parsed with the same parser the engine uses, so syntax errors are the same `EngineError`s.
- `schema` is the input's Polars schema. Each sub-expression is compiled with the engine's own `Compiler` against an empty frame of that schema, so every translation knows the exact type of its arguments at export time and needs no run-time type checks.
- `resolve(name)` may return an `Expr` to use for a field reference instead of `F.col(...)`. Multi-Row Formula uses it to turn `[Row-1:x]` into `F.lag(...)`, and Multi-Field Formula to put the current field in place of the placeholder. It returns `None` to keep the plain column.
- `typing` is passed to the `Compiler` for references `resolve` replaces, so their types are known too.

`Translator` walks the parsed tree:

| Node | Becomes |
|---|---|
| literal | `raw(value)`: plain Python, made into `F.lit` only where a Column is needed |
| field | `F.col("name")` (or just `"name"` as a function's first argument), or what `resolve` returns |
| `-x`, `not x` | `-x`, `~x` (`isNotNull()` for `not IsNull(x)`) |
| `a + b` | `a + b` for numbers. For text, the whole chain of `+` becomes one `F.concat(…)`, with non-text parts cast to `string` |
| `a % b` | `F.pmod(a, n)` for a positive literal divisor, else `((a % b) + b) % b`: the sign follows the divisor, as in Polars |
| other operators | `a & b`, `a == b`, `a / b`, … with parentheses only where precedence needs them |
| `if … then … elseif … else … endif` | `F.when(c1, v1).when(c2, v2).otherwise(v)` |
| function call | the entry in `TRANSLATIONS` |

A call is checked the same way the engine checks it: the function name is looked up in `FUNCTIONS` and the argument count compared with its minimum and maximum. Each argument becomes an `Arg`, which holds its `Expr`, its Polars type, the function name and its position. Arguments that must be fixed (Round's digits, a date unit, a regex for RegexMatch, a date format) use `value()`, `integer()` or `text()`:

- `value()` raises `formula_literal_required` when the argument was a field or an expression.
- `integer()` raises `formula_whole_number_required` when the value is not a whole number.

`string()` gives the argument cast to text unless it already is text, and `timestamp()` gives a date as a timestamp.

## TRANSLATIONS

Every function in `FUNCTIONS` has an entry. Most map straight onto a Spark function through `plain(name)` (`F.name(args…)`). These are specialised:

| Functions | Translation |
|---|---|
| Contains | `.contains`, with both sides lowered when case is ignored |
| Left, Right, Substring | `F.substring(text, start, length)` with the start worked out at export for literal counts. Negative or computed counts use `.substr` with `F.length`, as Polars does |
| Find | `F.coalesce(F.instr(text, "x") - 1, F.lit(-1))` |
| Concat | `F.concat_ws("", …)` over text |
| PadLeft, PadRight | `F.when(F.length(x) < w, F.lpad(x, w, fill)).otherwise(x)`, which keeps text longer than the width |
| TextBefore, TextAfter, TextBetween | `substring_index` and `split(…, 2)[1]` for a literal delimiter, `position` and `substr` otherwise, null when the delimiter is missing |
| Split | `F.split` with the delimiter escaped as a regex |
| RegexMatch | `.rlike("^(?:pattern)$")` |
| RegexExtract | `regexp_extract`, null when the pattern does not match |
| Clean | `regexp_replace` of control characters |
| ToNumber, ToInteger, ToString | `.cast("double")`, `.cast("bigint")`, `.cast("string")` (after `F.bround` when digits are given) |
| ToBoolean | `F.when` over `isin("true", "yes", "1", "1.0")` / `isin("false", "no", "0", "0.0")` on the lowered, trimmed text |
| ToDate, ToDateTime, DateParse, DateFormat | `to_date` / `to_timestamp` / `date_format` with the format converted by [patterns.md](patterns.md) |
| IsEmpty | `isNull()`, or also `== ""` for text |
| Round | `F.bround`, which rounds half to even, as Polars does |
| Ceil, Floor, Trunc, Sign, Pow | integers pass through or stay integers. Floats are cast back to their own type |
| Log | `F.log(base, x)` |
| Mod, IsEven, IsOdd | floored modulo as above |
| Min, Max | `F.least`, `F.greatest` |
| Weekday | `F.weekday(x) + 1`, so Monday is 1 |
| TimeOnly, DayName, MonthName | `date_format` with `HH:mm:ss`, `EEEE`, `MMMM` |
| TotalDays … TotalSeconds | the interval's microseconds divided by the unit |
| StartOfMonth, StartOfYear, EndOfMonth, EndOfYear | `trunc` / `last_day` / `make_date` for dates, `date_trunc` and intervals for datetimes, so a date stays a date |
| DateAdd | `date_add` for days and weeks, `add_months` for months and years on dates, `F.make_interval` otherwise. Units are checked against the engine's units |
| DateDiff | `datediff` for two dates, else `unix_seconds` differences divided by the unit |
| DateTrunc | `trunc` for dates (year, month, week), `date_trunc` for datetimes |
| JsonGet | `get_json_object` with the path made into `$.path` |
| JsonEncode | `to_json` for records and lists, else the value encoded through a one-item array |
| Field | `.getField("name")` |
| ListGet, ListFirst, ListLast | `x[i]` for a literal non-negative position, `element_at` otherwise, which gives null when out of range |
| ListJoin | `array_join`, casting the array to `array<string>` first when needed |
| ListSum, ListMean | `F.aggregate` over the array, skipping nulls |
| Null | a `None` literal (`null` is a keyword in the engine's grammar, so it never arrives as a call) |
