# Detect Types (`tools/auto_field.py`, key `auto_field`)

Gives text fields the type their values fit, like Alteryx's Auto Field. Input → **Output**.

| Setting | Notes |
|---|---|
| Fields to check | Text fields to look at. None ticked checks every text field. Ticking a field that isn't text raises `not_text_field`. |
| Detect true/false, Detect numbers, Detect dates and times | All on. Untick a family to keep those values as text (for example, keep `yes`/`no` columns as text). |
| Number format | Plain (`1234.56`). Also `1,234.56` (commas are thousands separators), `1.234,56` (dots are thousands separators and the comma is the decimal mark) and `1 234,56` (spaces, including non-breaking spaces, are thousands separators). |
| Ignore currency symbols in numbers | Off. When on, `$`, `€`, `£`, `¥` and every other currency symbol are removed before the number is read, so `$1,200` becomes 1200. |
| Treat numbers with leading zeros as numbers | Off. When on, `007` becomes 7. |
| Date order | Automatic. **Day first** reads `03/04/2021` as 3 April; **Month first** as March 4; **Year first** reads `2021-04-03`. Day first and Month first also accept year-first dates. The same orders apply to dates with times. See [date_formats.md](date_formats.md). |

For each field it trims every value, treats empty values as null, and tries these types in order, taking the first that **every** non-empty value fits:

| Type | Values |
|---|---|
| Boolean | `true`, `false`, `yes`, `no` in any case |
| Int64 | whole numbers |
| Float64 | numbers |
| Date | dates such as `2024-03-01`, or in the chosen date order |
| Datetime | dates with times |
| Time | times such as `14:30` or `2:30 PM` |

A field stays text when:

- any value fits none of the types;
- it has no non-empty values;
- a number is written with leading zeros (`007`, `-01`), as codes, account numbers and zip codes are, unless you ticked the option above. Turning those into numbers would lose the zeros.

Fields that change type have their values trimmed and empty values turned into null. Other fields are left exactly as they were.

**This tool reads its input while planning**, because the output types depend on the values. The check is one pass over the chosen fields. A preview of a large file therefore reads the whole file once for this step. After a run, the result is reused from the [cache](../engine/cache.md) until something upstream changes.
