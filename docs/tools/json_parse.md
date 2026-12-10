# Parse JSON (`tools/json_parse.py`, key `json_parse`)

Reads a text field of JSON. Each row is parsed into columns, into a nested value, or into values picked by path. Input → **Output**.

| Setting | Default | Shown for | Notes |
|---|---|---|---|
| JSON field | (none) | always | Required. Text fields only (`not_text_field`). |
| Result | Expand into columns | always | **Expand into columns** turns a JSON object into one column per key. **Replace with the nested value** keeps one field, now a record (struct) or list. **Extract values by path** adds one field per path. |
| Values to extract | (none) | extract | Required in that mode. A table of **Path**, **New field name** and **Type** (see below). |
| Remove the JSON field afterwards | off | extract | |
| Prefix new columns with the field name | on | expand | `{"a":1}` in field `j` becomes column `j.a`. When off, it becomes `a`. |
| Separator | `.` | expand | Goes between the field name and the key. |
| Levels of nested records to expand (0 = every level) | 1 | expand | 1 expands the top object only; nested objects stay as record columns. More levels expand them too, as [Expand Record](unnest.md) does; 0 keeps going until no record is left. |
| Store the result in a new field (blank = replace the JSON field) | (empty) | expand, nested | The parsed value goes into this field and the JSON text stays. In expand mode the new columns are named from it. |
| Text that is not valid JSON | Stop with an error | always | Stop gives `bad_json`, naming the field and Polars' reason (for example `EOF while parsing an object`). **Leave empty** treats such text as null. |
| Rows to read for the structure (0 = all) | 0 | expand, nested | How many non-empty values are read to work out the structure. |

## Extracting by path

Each row of **Values to extract** picks one value from every JSON text:

| Column | Meaning |
|---|---|
| Path | `user.name`, `items[0].id`, `['odd key']`, or a full JSONPath starting `$`. Anything else gives `bad_value`. |
| New field name | Defaults to the path without `$.`, e.g. `user.name`. A name already used gives `duplicate_field`. |
| Type | Optional, with the same friendly names as in [Formula](formula.md); empty leaves the value as text. Objects and lists come out as their JSON text. |

A path that is missing in a row gives null there. Extracting reads each text on its own, so it does not need to work out a structure first.

## How expand and nested work

1. **Structure.** `infer` reads the non-empty values (all of them, or the first *n*) and works out one shared type, so every key that appears in any row becomes a column. Each value is wrapped as `{"v": …}`, one per line, and read with Polars' NDJSON reader, which supports objects, arrays, numbers, text, `true`/`false` and `null` at any depth.
2. **Parse.** The field is decoded with that type. Empty or whitespace-only text becomes null. A key missing in a row is null in that row.
3. **Expand.** If the top-level value is an object, its keys become columns in place of the field, to the chosen number of levels. Lists stay as list columns: use [Expand List](explode.md) to give each item a row.

If the JSON is an array, number or text at the top level, the field is replaced by that value even in Expand mode, since there are no keys to expand. When every value is empty the input passes through unchanged.

Reading a sample (setting rows above 0) is faster on large data, but a key seen only after the sample is ignored.
