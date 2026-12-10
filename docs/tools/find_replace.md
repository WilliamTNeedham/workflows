# Replace Values (`tools/find_replace.py`, key `find_replace`)

Replaces values in one or more fields of any type, like Power Query's Replace Values. Input (and an optional **Lookup table**) → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Fields | (none) | Fields to change, of any type. None ticked means every text field. Ticking a record, list or binary field raises `nested_field`. |
| Find | (none) | Required (`missing_setting`) except for Whole value, where an empty Find replaces empty text. Spaces count. |
| Replace with | (empty) | Can be empty, which deletes what was found. |
| Match | Part of the text | See below. |
| Replace with null instead | off | Matching values (part of the text, whole, pattern, start or end) become null and keep the field's type; Replace with is ignored. |
| Lookup field to find, Lookup field to replace with | (none) | For the lookup table mode: two fields of the lookup table. |
| Match case | on | Off ignores upper/lower case when finding. |

| Match | Does |
|---|---|
| Part of the text | Replaces every occurrence inside each value. `Find` and `Replace with` are taken literally, so `$` and `.` are ordinary characters. |
| Whole value | Replaces values that equal `Find` exactly (after case folding when Match case is off). Other values are untouched. |
| Start of the text | Replaces only the beginning of values that start with `Find`: `Replace with` takes the place of that prefix and the rest of the value stays. |
| End of the text | The same for values that end with `Find`. |
| From a lookup table | Connect a second input, the **Lookup table**, with a field of values to find and a field of values to replace them with. A value equal to a "find" value (whole value, honouring Match case) becomes the matching "replace" value; other values stay. If the table lists a value twice the first row wins. The table is read once when the tool is built. Without it the tool raises `input_not_connected`. |
| Pattern (regular expression) | `Find` is a regular expression (Rust regex syntax). `Replace with` can use `$1`, `$2`, … or `${name}` for captured groups, and `$$` for a literal `$`. An invalid pattern raises `bad_pattern` with the reason, e.g. "unclosed group". |

Null values stay null. Other fields are not touched.

## Fields that are not text

A number, date, datetime, time, boolean or other simple field is compared by its text form, as `Find` is text: `22`, `1.5`, `2024-01-02`, `2024-01-02 03:04:05.000000` (datetimes show microseconds), `true`.

- **Whole value** and **From a lookup table** change the matching values and converts the result **back to the field's type**. A replacement that doesn't convert (`abc` in a whole-number field) becomes null, not an error. The field keeps its type.
- **Part of the text**, **Pattern**, **Start of the text** and **End of the text** work on the text form and produce text, so the field becomes a text field. Use Whole value to keep the type.

Fields that aren't ticked are never touched; "none ticked" still means only the text fields.
