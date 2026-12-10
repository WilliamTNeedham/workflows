# Date formats (`tools/date_formats.py`)

Shared by [Convert Dates](date_time.md) and [Detect Types](auto_field.md).

## Styles

| Constant | Label | Reads | Writes |
|---|---|---|---|
| `AUTO` | Automatic | the formats Polars recognises (ISO and the usual year-first and day-first forms) | the ISO form of the type (`%Y-%m-%d`, `%H:%M:%S`, `%Y-%m-%d %H:%M:%S`) |
| `DAY_FIRST` | Day first (31/12/2024) | `dd/MM/yyyy`, `dd-MM-yyyy`, `dd.MM.yyyy`, then year-first | `%d/%m/%Y` |
| `MONTH_FIRST` | Month first (12/31/2024) | `MM/dd/yyyy`, `MM-dd-yyyy`, then year-first | `%m/%d/%Y` |
| `YEAR_FIRST` | Year first (2024-12-31) | `yyyy-MM-dd`, `yyyy/MM/dd`, `yyyy.MM.dd`, `yyyyMMdd` | `%Y-%m-%d` |
| `LONG` | Long (31 December 2024) | `31 December 2024`, `December 31, 2024`, short month names, `Tuesday, December 31, 2024` | `%d %B %Y` |
| `CUSTOM` | Custom format | the pattern the user typed | the pattern the user typed |

Date-times accept each date form followed by `HH:mm:ss` (with optional fractions), `HH:mm`, a `T` separator, or a 12-hour time with AM/PM. Two-digit years are not guessed; use a custom format with `yy` for them.

## Functions

| Name | Meaning |
|---|---|
| `to_strftime(pattern, writing)` | A pattern with a `%` is a strftime pattern and passes through unchanged. Otherwise it is read as a .NET/Excel style pattern: `yyyy yy MMMM MMM MM M dddd ddd dd d HH H hh h mm m ss s fff tt`, with `'quoted text'` kept literally. Case matters (`MM` months, `mm` minutes). When writing, the single-letter forms are not zero-padded (`%-d`); when reading they accept one or two digits. |
| `read_date(text, order)`, `read_datetime(text, order)` | Text to Date / Datetime, trying the patterns of `order` in turn; the first that fits wins and anything that fits none is null. |
| `read_time(text)` | Text to Time from `HH:mm:ss`, `HH:mm` or 12-hour forms. |
| `EPOCH_DAYS` | `1899-12-30`, the day Excel's serial number 0 stands for (used for Excel serial numbers, which count days from it). |
