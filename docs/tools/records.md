# JSON records (`tools/records.py`)

Turns parsed JSON into a table. Shared by [Read File](input_data.md) (JSON files with a records path) and [Web API](api_input.md).

- `dig(value, path)`: follows a dotted path (`data.items`, `rows.0.list`) through objects and arrays and returns what is there, or `MISSING` when a step does not exist. An empty path returns the value itself. Spaces around a step are ignored.
- `records_of(found)`: the list of records in a value. A list gives its items, `null` gives none, anything else is one item. An item that is not an object becomes `{"value": item}`.
- `to_frame(records, source)`: one table from the records. The structure is inferred from every record, so a key that appears late is still a column; nested objects stay record fields and arrays stay list fields. An empty list gives an empty table. Records that cannot be combined raise `bad_json` with `source` as `field`.
