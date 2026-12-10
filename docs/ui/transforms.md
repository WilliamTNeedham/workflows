# Column transforms (`ui/transforms.py`)

The data behind the column menu's **Transform** submenu and the list expand menu ([expand_menu.md](expand_menu.md)): which formula each menu entry writes, grouped by column type. A transform replaces the column in place through a Formula step ([main_window.md](main_window.md#column-actions)).

## `Transform`

`Transform(label, template, ask=Ask.NONE)` is a frozen dataclass. `template` is a formula with two marks: `{field}`, replaced by the column's reference (`field_reference`, so `a]b` becomes `[a]]b]`), and `{arg}`, replaced by the answer to a question. Both marks are filled in one pass, so a column called `{arg}` or a separator holding `{field}` is safe. `ask` says whether to ask one (`Ask.NONE`, `DIGITS` or `SEPARATOR`).

| Group | Entries (label: formula) |
|---|---|
| `Text` | lowercase: `Lower`, UPPERCASE: `Upper`, Capitalize each word: `Title`, Trim: `Trim`, Clean: `Clean`, Length: `Length` |
| `Number` | Round… (asks decimal places): `Round(x, n)`, Round up: `Ceil`, Round down: `Floor`, Absolute value: `Abs`, Square root: `Sqrt` |
| `Date` (dates) | Year, Month, Day, Quarter, Week of year (`WeekOfYear`), Day of week (`Weekday`), Day name (`DayName`), Month name (`MonthName`), Start of month (`StartOfMonth`), End of month (`EndOfMonth`) |
| `Date/Time` | Date only (`DateOnly`), Time only (`TimeOnly`), Hour, Minute, then every `Date` entry |
| `Time` | Hour, Minute, Second |
| `Duration` | Total days, Total hours, Total minutes, Total seconds (`TotalDays`, `TotalHours`, `TotalMinutes`, `TotalSeconds`) |
| `True/False` | Invert: `Not([x])`, To text: `ToString` |
| `Record` | To JSON text: `JsonEncode` |
| `List` | Extract values… (asks a separator): `ListJoin(x, 'sep')`, Count items: `ListLength` |

`TRANSFORMS` maps each group name to its tuple. The formula functions are those of the [formula library](../formula/functions.md).

## Helpers

- `group_of(dtype)`: `Text` for strings, `Record` for structs, `List` for lists and arrays, `Date` for dates, `Date/Time` for date-times, `Time`, `Duration`, `True/False` for booleans, `Number` for numerics, and `""` for any other type (which then has no Transform menu).
- `accepts_text_tools(dtype)`: true unless the type is a record, list or binary. The column menu offers Replace values and Split for these.
- `expression(transform, field, arg="")`: the template with both marks filled in.
- `ask_argument(parent, transform) -> str | None`: shows the question and returns what to put in `{arg}`, or `None` when the dialog is cancelled. `DIGITS` is a number box from -15 to 15 (default 0). `SEPARATOR` is a text box (default `, `) and returns `text_literal(text)`, so any text works, including one with quotes. `NONE` returns an empty string without asking.

The escaping helpers `field_reference` and `text_literal` live in the [formula lexer](../formula/lexer.md).
