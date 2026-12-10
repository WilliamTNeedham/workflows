# Convert Dates (`tools/date_time.py`, key `date_time`)

Reads dates and times from text or numbers, writes them as text or numbers, changes their type, or changes their time zone. Input → **Output**.

| Setting | Default | Shown for | Notes |
|---|---|---|---|
| Field | (none) | always | Required. |
| Convert | Text to date/time | always | See the table below. |
| Read as | Date | text to date/time, number to date/time, change type | Date, Datetime (microseconds) or Time. |
| Date style | Automatic | text to date/time, date/time to text | A style from [date_formats.md](date_formats.md): Automatic, Day first, Month first, Year first, Long, or Custom format. |
| Custom format | (empty) | Date style = Custom format | Either Excel-style tokens (`dd/MM/yyyy HH:mm`, `MMM yyyy`, `h:mm tt`) or a [chrono format](https://docs.rs/chrono/latest/chrono/format/strftime/index.html) (`%d/%m/%Y`). |
| Number counts | Excel serial number | number to date/time, date/time to number | **Excel serial number** (days since 1899-12-30, fractions are the time of day), **Unix seconds** or **Unix milliseconds** (since 1970-01-01). |
| Time zone of the values | (empty = UTC) | change time zone | The zone a datetime without one is in, e.g. `Europe/London`. |
| Convert to time zone | (empty = keep) | change time zone | The zone to show the same instant in. |
| Remove the time zone afterwards | off | change time zone | Keeps the local clock time and drops the zone. |
| New field name | (empty) | always | When empty the field is replaced. Otherwise the result goes into this new field. |

| Convert | Needs | Gives |
|---|---|---|
| Text to date/time | text (`not_text_field`) | the **Read as** type. Text is trimmed first; text that does not match becomes null. |
| Date/time to text | a date, datetime or time (`not_date_field`) | text in the **Date style**; Automatic writes ISO (`%Y-%m-%d`, `%H:%M:%S`, `%Y-%m-%d %H:%M:%S`). Times always use the custom format or ISO. |
| Number to date/time | a number, or text holding one (`not_number_field`) | the **Read as** type. |
| Date/time to number | a date or datetime (`not_date_field`) | Excel serials as decimals; Unix counts as whole numbers. A zoned datetime counts its local clock time. |
| Change date/time type | a date, datetime or time (`not_date_field`) | the **Read as** type: datetime to date drops the time, date to datetime is midnight. |
| Change time zone | a datetime (`not_date_field`) | the same instants in the new zone. A zone name Polars does not know gives `bad_value`. |

A Filter with *is null* after reading text finds the rows that didn't parse. Workflows saved with only a format (before Date style existed) open with Date style = Custom format.
