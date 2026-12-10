# Cross Join (`tools/append_fields.py`, key `append_fields`)

Adds the source's fields to every target row. Two inputs: **Target** (T) and **Source** (S) → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Source fields to add (none ticked = all) | all | Only the ticked source fields are added, in source order. |
| Source rows to use | All rows (every combination) | **First row only** pairs every target row with the source's first row, so the row count never grows. |
| Prefix for source fields whose name is taken | (empty) | |
| Suffix for source fields whose name is taken | `_source` | A source field named like a target field becomes `<prefix>name<suffix>`, e.g. `amount_source`, repeated until the name is free ([join_keys.md](join_keys.md)). When both are empty the suffix `_source` is used. |

With all rows, every target row is paired with every source row (a cross join), so the output has *target rows × source rows* rows. The usual case is a one-row source such as a total or a run date: summarize the whole table, then append that total to every row to work out shares.
