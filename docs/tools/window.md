# Window Calculations (`tools/window.py`, key `window`)

Adds one new field per chosen field, computed over nearby rows or the whole group. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Fields | (none) | Required. |
| Calculation | Moving Average | See below. |
| Rows in the window | 3 | Moving calculations. |
| Window covers | Current and previous rows | Moving calculations: also **Rows around the current row** (centred) and **Current and next rows**. |
| Leave empty until the window is full | off | Moving calculations: off computes partial windows at the edges. |
| Rows back or ahead | 1 | Previous/next value and changes. |
| Calculate within each | (none) | Group fields: windows never cross groups. |
| Order rows by / Order | (none) / Ascending | Order used for the calculation; the output keeps the input order. |
| New field name prefix / suffix | (empty) / the calculation's name | With both empty the new field is `<field>_<Calculation>`, for example `amount_MovingAverage`. |

| Calculation | Result |
|---|---|
| Moving Average, Sum, Min, Max, Median, Std Dev | over the window |
| Moving Count | non-null values in the window (any type) |
| Previous Value, Next Value | the value that many rows back or ahead (any type) |
| Change from Previous | value minus the previous value (numbers, dates and times) |
| Percent Change from Previous | (value / previous − 1) × 100; null when the previous value is 0 |
| Group Total, Group Average | over the whole group, on every row |
| Percent of Group Total | value / group total × 100; null when the total is 0 |

Other calculations need number fields (`not_number_field`). Errors: `missing_setting`, `missing_column`, `not_number_field`.
