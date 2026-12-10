# Expand Record (`tools/unnest.py`, key `unnest`)

Expands record (struct) fields, such as those from [Parse JSON](json_parse.md) in nested mode, into one column per key. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Record fields | (none = every record field) | A ticked field that isn't a record gives `not_struct_field`. |
| Keys to keep, one per line | (empty = every key) | Only these keys of the chosen record fields become columns, in the order listed. Keys are the top level of the record. |
| Prefix new columns with the field name | on | Key `k` of field `o` becomes `o.k`. When off it becomes `k`, which fails if that name is taken. |
| Separator | `.` | Goes between the field name and the key. |
| Levels to expand (0 = every level) | 1 | Records found inside the new columns are expanded again, up to this many levels in all; 0 keeps going until no record is left. Keys to keep apply to the first level only. |
| A listed key a record does not have | Stop with an error | Stop gives `missing_key` (`field`, `key`). **Fill with empty values** adds the column with nulls. |

With keys listed, the other keys are dropped along with the record field, and the new columns sit where the field was. With one level, a record inside a record becomes a record column named `o.inner`, which a second Expand Record (or more levels) expands. With no record fields the input passes through.
