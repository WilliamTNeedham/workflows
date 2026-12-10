# Join (`tools/join.py`, key `join`)

Matches rows of two inputs on key fields, with Alteryx's three outputs and every Power Query join kind. Inputs **Left**, **Right** → **Joined**, **Left only**, **Right only**.

| Setting | Default | Notes |
|---|---|---|
| Join on | (none) | Required. Rows of Left field ↔ Right field; all pairs must match. Names may differ; types are reconciled as in [join_keys.md](join_keys.md). |
| Join kind | Inner | What **Joined** holds: **Inner** (matching rows only), **Left Outer** (all left rows), **Right Outer** (all right rows), **Full Outer** (all rows from both), **Left Anti** (left rows with no match), **Right Anti** (right rows with no match). |
| Ignore upper and lower case in text keys | off | |
| Ignore spaces around text keys | off | |
| Empty keys match each other | off | Off: rows with null keys never match and go to the "only" outputs. |
| Merge each pair of key fields into the left one | off | Outer joins: the left key takes the right key's value where the left row is missing, and the right key field is dropped. |
| Left fields to keep / Right fields to keep | all | Ticked fields only, in input order. Applies to every output. |
| Prefix / Suffix for clashing right fields | `Right_` / (empty) | For kept right fields whose name the left side already has (repeated until unique). |
| Match status field | (empty) | Inner and outer joins: a text field on **Joined** saying `Both`, `Left only` or `Right only`. |

- **Joined**: the chosen kind. Matching rows pair up one-to-one, so duplicate keys multiply. It holds the kept left fields, then the kept right fields (right keys included unless merged). Left Anti and Right Anti give the same rows as **Left only** and **Right only**.
- **Left only** / **Right only**: rows with no match on the other side, with their own kept fields only, whatever the join kind. Together with an Inner join they are Alteryx's L, J and R outputs.

Errors: `missing_setting` (no key pairs), `missing_column`.
