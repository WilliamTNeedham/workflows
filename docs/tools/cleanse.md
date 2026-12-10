# Clean Values (`tools/cleanse.py`, key `cleanse`)

Tidies the values of the chosen fields: **Fields (empty means every field)**. Input → **Output**. Text options only touch text fields; the null options touch the types they name; other types pass through.

## Text, in the order they are applied

| Setting | Default | Effect |
|---|---|---|
| Replace line breaks and tabs with a space | off | Runs of line breaks, tabs and other line separators become one space. |
| Remove non-printable characters | off | Removes control and invisible format characters (Power Query's Clean). |
| Remove all spaces | off | Removes every whitespace character. |
| Remove digits | off | Removes every Unicode digit. |
| Remove letters | off | Removes every letter, in any script. |
| Remove punctuation and symbols | off | Removes every punctuation and symbol character (`! , . - _ $ + =` and the like). |
| Remove these characters | empty | Removes each listed character, e.g. `-()` . |
| Remove accents | off | `é` becomes `e`, `ñ` becomes `n` (Unicode decomposition, then dropping the accent marks). |
| Collapse repeated spaces | off | Runs of whitespace become one space. |
| Trim leading and trailing spaces | on | |
| Change case | Unchanged | Upper, Lower, Title or Sentence (first letter capital, the rest lower case). |
| Replace empty text with null | off | `""` becomes null. |
| Replace null text with blank | off | Null text becomes `""` (wins over the previous option when both are ticked). |

## Numbers and rows

| Setting | Default | Effect |
|---|---|---|
| Replace null numbers with 0 | off | Nulls in integer, decimal and fixed-decimal fields become 0. |
| Replace NaN and infinity in decimal numbers with null | off | Floating-point `NaN` and `±inf` become null (done before the zero fill). |
| Drop rows where every field is empty | off | Considers the chosen fields: a value is empty when it is null, or text that is blank after trimming. |
| Drop fields that have no values | off | Removes chosen fields that are entirely empty by the same rule. This reads the input once to find them. |

Workflows saved before these options existed keep their behaviour: every new option is off. The one change is that "drop rows where every field is empty" now also drops rows whose text is blank, not only null.
