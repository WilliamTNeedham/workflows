# Pivot (`tools/cross_tab.py`, key `cross_tab`)

Pivots long data to wide: each distinct value of one field becomes a column. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Group by | (none) | Required. One or more fields that identify an output row. |
| New column headers from | (none) | Required. The field whose values become column names (converted to text). |
| Values from | (none) | Required. The field to put in the cells. |
| Combine values with | Sum | An [aggregate](aggregates.md), used when a group has several values for one header. |
| Separator | `, ` | Concatenate only: goes between the joined values. |
| Order of new columns | Order of first appearance | Or **Ascending** / **Descending** by the header field's own values (so numbers and dates sort as numbers and dates); a null header goes last. |
| Fill empty cells with (blank = null) | (empty) | A value for combinations with no rows, converted to the cells' type; text that does not fit gives `bad_value`. |
| New column name prefix | (empty) | Put before every new column name, e.g. `Q_` gives `Q_2024`. |
| Name for empty headers | `Null` | The column name used for rows whose header value is null. |

A new column whose name (with its prefix) equals a Group by field gives `duplicate_field`.

This tool has to know the new column names before planning can continue, so it runs a small query for the distinct header values while planning. On very large inputs, put a Filter or Sample upstream while designing.
