# Messages and errors (`engine/messages.py`)

Errors and notices are kept as **data** (a code plus details) and turned into text only when displayed.

- **`Level`**: `info`, `warning`, `error`.
- **`Message(level, code, node, detail)`**: frozen. `node` is the node id or `None` for workflow-wide messages. `detail` holds the values the template needs, kept in their own types (paths stay `Path`, counts stay `int`). `render()` fills the template, and an unknown code renders as the code itself.
- **`EngineError(code, **detail)`**: the exception tools, the formula compiler and the workflow raise. `message(level, node)` converts it to a `Message`.
- **`TEMPLATES`**: one `str.format_map` template per code. To add a code, add its template here.

| Code | Detail keys | Raised by |
|---|---|---|
| `missing_setting` | setting | tools |
| `out_of_range` | setting, minimum | Sample |
| `file_not_found`, `unknown_format` | path | Input/Output |
| `format_needs_package` | format, package | Input (Excel) |
| `no_files`, `mixed_formats` | path | Read File (patterns and folders) |
| `bad_delimiter` | value | Read File, Enter Data, Write File |
| `decimal_comma_delimiter` | | Read File, Enter Data, Write File |
| `unknown_encoding` | encoding | Read File, Enter Data |
| `encode_failed` | encoding, text | Write File |
| `missing_sheet` | path, sheet | Read File (Excel) |
| `missing_table` | path, table | Read File (Excel) |
| `missing_records` | path, records | Read File (JSON) |
| `bad_range` | range | Read File (Excel) |
| `file_exists` | path | Write File |
| `write_failed` | path, text | Write File |
| `append_unsupported` | format | Write File |
| `unsupported_combination` | option, other | Write File |
| `token_failed` | url, text | Web API |
| `missing_column` | column | tools |
| `unknown_type` | type | casting |
| `bad_value` | value, kind, field | [conditions](../tools/conditions.md) |
| `missing_value` | field | conditions |
| `unknown_operator` | operator | conditions |
| `operator_not_for_type` | operator, field, kind | conditions |
| `not_text_field`, `not_number_field` | field | Detect Types, Running Total, Parse JSON, Convert Dates |
| `nested_field` | field | Replace Values, Split Column, Append Rows, Unpivot, for a record, list, array, binary or object field |
| `not_struct_field`, `not_list_field`, `not_date_field` | field | Expand Record, Expand List, Convert Dates |
| `duplicate_field` | field | Select Columns, Row Number, Merge Columns, Rank, Bin, Conditional Column, when an output name is already taken |
| `bad_json` | field, text | Parse JSON (`field` is the JSON field), API Input (`field` is the URL) |
| `missing_key` | field, key | Expand Record, when a listed key is not in the record field |
| `append_type_mismatch` | field, first, second | Append Rows, when a field's type differs between inputs and the tool is set to stop |
| `http_error` | status, url, reason | API Input |
| `network_error` | url, text | API Input |
| `missing_path` | path, url | API Input |
| `bad_pattern` | pattern, text | Replace Values |
| `bad_fragment` | (none) | pasting something that isn't workflow tools |
| `input_not_connected` | port | executor |
| `unknown_tool` | tool | executor |
| `skipped` | (none) | executor |
| `cycle`, `invalid_connection` | (none) | workflow |
| `not_a_workflow` | path | workflow load |
| `engine_error` | kind, text | executor (any other exception) |
| `written` | rows, path | Output |
| `run_complete` | nodes, seconds | executor |
| `run_complete_reused` | nodes, seconds, reused | executor, when some tools came from the [cache](cache.md) |
| `formula_*` | see [formula/README.md](../formula/README.md) | formula |
