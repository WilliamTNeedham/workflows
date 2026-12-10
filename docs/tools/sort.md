# Sort Rows (`tools/sort.py`, key `sort`)

Orders rows. Input → **Output**.

**Sort by** table, one row per key; earlier rows take priority:

| Column | Choices | Meaning |
|---|---|---|
| Field | an input field | The field to order by. |
| Order | Ascending, Descending | Direction for this key. |
| Text | Case sensitive (default), Ignore case, Natural, Natural, ignore case | How text compares. Case sensitive puts every capital letter before every small letter. Ignore case compares the lower-cased text. Natural reads digit runs as numbers, so `file2` comes before `file10`; digit runs are compared up to 20 digits. Other field types ignore this column. |
| Nulls | Default, First, Last | Where this key's nulls go. Default follows **Put nulls last unless a field says otherwise** (on by default). |

The sort is stable: rows that tie on every key keep their input order. At least one field is required. Rows saved before the Text and Nulls columns existed sort as before (case sensitive, nulls by the global setting).
