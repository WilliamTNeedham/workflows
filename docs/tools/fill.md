# Fill Missing (`tools/fill.py`, key `fill`)

Fills missing values from neighbouring rows, with a fixed value, or with a statistic of the field. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Fields | (none = every field except the group fields) | |
| Fill | Down | See the table below. |
| Value | (empty) | With a value only. Read as the field's type, the same way as Filter's values ([conditions.md](conditions.md#values)), so `0` works for numbers and `2024-01-31` for dates. |
| Fill at most this many rows in a row | 0 (no limit) | Down, Up and Down then up. A gap longer than the limit is only filled for that many rows next to the value. |
| Restart for each (optional) | (none) | Groups: values, statistics and interpolation never cross from one group into another. Rows keep their order. |
| Treat empty text as missing | on | Text that is empty or only spaces is filled too, not only nulls. |
| Treat NaN as missing | off | Decimal fields: `NaN` counts as a gap (and is left out of averages). |

| Fill | Puts into each gap |
|---|---|
| Down | the last value above |
| Up | the next value below |
| Down, then up | the last value above, and for a gap at the start the next value below |
| With a value | the one **Value** |
| With the average / median | the mean or median of the field's values (of the group's, when grouped). Number fields only; a whole-number field gets the result rounded. |
| With the most common value | the most frequent value (the smallest among ties). Any field except records and lists. |
| With the lowest / highest value | the minimum or maximum. Any orderable field, so text, dates and true/false work too. |
| By interpolating between values | a straight line between the value above and the value below. Number fields only; gaps at the start or end stay null. |

The statistic fills and interpolation skip fields that do not fit when **Fields** is empty. When you tick a field that does not fit (the average of text), the tool raises `not_number_field`, or `nested_field` for records and lists.

Typical use: a report exported with the region written only on its first row. Fill down on the region fixes every row.

The Data panel's column menu has **Fill down** and **Fill up**, which add this tool as a step (see [main_window.md](../ui/main_window.md#column-actions)).
