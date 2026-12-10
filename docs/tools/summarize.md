# Group By (`tools/summarize.py`, key `summarize`)

Groups rows and aggregates them. Input → **Output**.

**Actions** table:

| Column | Meaning |
|---|---|
| Field | input field |
| Action | `Group By` or any [aggregate](aggregates.md) |
| Option | the extra value some aggregates take, such as the separator for Concatenate or the weight field for Weighted Average (see [aggregates.md](aggregates.md)). |
| Output name | optional. Defaults: Group By keeps the field name, other actions use `Action_Field` without spaces, e.g. `Sum_amount` or `CountDistinct_id`. |

| Setting | Default | Notes |
|---|---|---|
| Order of groups | Order of first appearance | Or **Ascending** / **Descending** by the Group By fields, nulls last. |

Output has one row per distinct combination of Group By fields. Group By fields come first, then the aggregates in table order. With no Group By rows, the whole input becomes one summary row. The same field can appear in several rows with different actions.
