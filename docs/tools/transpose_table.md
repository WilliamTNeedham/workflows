# Transpose (`tools/transpose_table.py`, key `transpose_table`)

Swaps rows and columns, like Power Query's Transpose: each input row becomes a column, and each input field becomes a row. Input → **Output**. (To turn columns into Name/Value rows, use [Unpivot](transpose.md).)

| Setting | Default | Notes |
|---|---|---|
| Take the new column names from this field | (none) | Its values name the new columns, and it is left out of the result. Empty: columns are named from the prefix. |
| Name for columns without a header | `Column` | `Column1`, `Column2`, …, also used for empty header values. |
| Field listing the original field names | `Field` | The first output field holds the input field names. Blank leaves it out. |
| Type of the new columns | Automatic | **Automatic** keeps the type when every field shares it, else reconciles them as in [join_keys.md](join_keys.md) (whole numbers → Int64, numbers → Float64, dates → Datetime, anything else → text). **Text** always gives text. |

The input is collected, so the tool reads all its rows. Two new columns with the same name raise `duplicate_field`; a record or list field raises `nested_field`.
