# Unpivot (`tools/transpose.py`, key `transpose`)

Pivots wide data to long: each data field becomes one Name/Value row per input row. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Key fields | (none) | Copied onto every output row. |
| Data fields | all fields that are not keys | The fields to turn into rows. |
| Name field | `Name` | Holds the original field name. |
| Value field | `Value` | Holds the value. |
| Type of the value field | Common type (text when they differ) | When every data field has the same type the Value field keeps it. Otherwise they are widened to a common type as in [join_keys.md](join_keys.md) (numbers to a wider number, anything else to text). **Always text** converts every value to text. Record and list fields that would need converting give `nested_field`. |
| Skip rows with an empty value | off | Drops output rows whose value is null. |

Output order: for each data field in turn, all input rows. Errors: `missing_setting` (no data fields), `missing_column`, `nested_field`.
