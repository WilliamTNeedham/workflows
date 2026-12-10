# Lookup (`tools/lookup.py`, key `lookup`)

Adds fields from a lookup table to every input row, like Excel's XLOOKUP or Power Query's Merge with Expand. Every input row is kept, in order. Inputs **Input** and **Lookup** → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Match on | (none) | Required. Rows of Input field ↔ Lookup field; all pairs must match. Names may differ; types are reconciled as in [join_keys.md](join_keys.md). |
| Fields to bring in | all but the lookup fields | The lookup table's fields to add. |
| If several lookup rows match | Use the first match | **Use the last match**, or **Keep every match (adds rows)**, which repeats the input row once per match. |
| Ignore upper and lower case in text keys | off | |
| Ignore spaces around text keys | off | |
| Prefix / Suffix for clashing lookup fields | `Lookup_` / (empty) | For brought-in fields whose name the input already has. |
| Found field | (empty) | When set, a True/False field saying whether the row found a match. |

Rows with no match get nulls in the brought-in fields. Null keys never match.

Errors: `missing_setting` (no key pairs, or nothing to bring in), `missing_column`.
