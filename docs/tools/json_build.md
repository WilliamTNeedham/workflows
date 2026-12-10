# Build JSON (`tools/json_build.py`, key `json_build`)

Writes the chosen fields of each row as one JSON object into a new text field. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Fields | (none = every field) | The keys of the object, in field order. |
| New field name | `JSON` | Required. An existing field with that name is replaced. |
| Remove the fields that went into the JSON | off | Drops the chosen fields, leaving the JSON field. |

Nulls are written as `null`. Records and lists are written as nested objects and arrays, so Parse JSON → Build JSON gives back the same structure. Dates are written as text in ISO format.
