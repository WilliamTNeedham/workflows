# Field helpers (`tools/fields.py`)

Small helpers shared by the tools that pick fields by type or add a new field.

| Name | Meaning |
|---|---|
| `GROUPS`, `GROUP_CHOICES` | The type groups offered in settings: Text, Numbers, Dates and times, True/False, and Records, lists and other. They are the [condition families](conditions.md#type-families) under friendlier names. |
| `of_group(schema, group)` | The field names of that group, in input order. |
| `ensure_new(schema, name)` | Raises `duplicate_field` when `name` is already a field. Tools that add a field (Row Number, Rank, Bin) use it instead of letting Polars fail. |
| `ensure_unique(names)` | Raises `duplicate_field` for the first name that appears twice. |
