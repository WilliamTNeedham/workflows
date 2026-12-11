# patterns.py

`java(chrono)` converts a chrono/strftime date format, which Workflow uses everywhere, into the Java `DateTimeFormatter` pattern that Spark's `date_format`, `to_date` and `to_timestamp` take.

- Each `%` code is looked up in `JAVA`. For example `%Y` → `yyyy`, `%-d` → `d`, `%.3f` → `.SSS`, `%B` → `MMMM`, `%p` → `a`, `%z` → `XX`, `%F` → `yyyy-MM-dd` and `%%` → `%`.
- Text between codes is copied. Runs of letters (and `'`) are quoted, so `%d of %B` becomes `dd 'of' MMMM`, and a literal `'` is doubled.
- A `%` code with no Java equivalent is quoted as literal text rather than dropped.

Used by Convert Dates, DateFormat/DateParse/ToDate/ToDateTime in formulas, and the Output tool's date, datetime and time format settings.
