# Remove Duplicates (`tools/unique.py`, key `unique`)

Splits the rows into those with a distinct key and the duplicates. Input → **Unique**, **Duplicates**.

| Setting | Meaning |
|---|---|
| Unique by | The fields that form the key. Empty means every field. |
| Keep | **First row** (default): the first row of each key is Unique, later ones are Duplicates. **Last row**: the last row of each key is Unique. **Only rows that appear once**: Unique holds the keys that occur exactly once, and every row of a repeated key goes to Duplicates. |
| Ignore case in text | Compare text keys without regard to upper and lower case (`Bob` and `bob` are the same). |
| Ignore spaces around text | Compare text keys after trimming leading and trailing spaces. |

Null keys equal each other. Both outputs keep input order and the original values: ignoring case or spaces only changes the comparison, never the data.
