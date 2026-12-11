# Tools (`src/workflow/tools`)

`__init__.py` is the registry:

- `TOOLS`: every tool class, in palette order.
- `REGISTRY`: `{tool.key: tool}`, passed to the executor and the canvas.
- `CATEGORIES`: palette group order.

| Category | Tool (key) | Inputs → Outputs |
|---|---|---|
| Input & Output | [Read File](input_data.md) (`input`) | → Output |
| Input & Output | [Web API](api_input.md) (`api_input`) | → Output |
| Input & Output | [Enter Data](text_input.md) (`text_input`) | → Output |
| Input & Output | [Write File](output_data.md) (`output`) | Input → (writes a file) |
| Rows | [Filter Rows](filter.md) (`filter`) | Input → True, False |
| Rows | [Sort Rows](sort.md) (`sort`) | Input → Output |
| Rows | [Keep Rows](sample.md) (`sample`) | Input → Output |
| Rows | [Remove Duplicates](unique.md) (`unique`) | Input → Unique, Duplicates |
| Columns | [Select Columns](select.md) (`select`) | Input → Output |
| Columns | [Formula](formula.md) (`formula`) | Input → Output |
| Columns | [Formula for Each Column](multi_field_formula.md) (`multi_field_formula`) | Input → Output |
| Columns | [Formula Across Rows](multi_row_formula.md) (`multi_row_formula`) | Input → Output |
| Columns | [Row Number](record_id.md) (`record_id`) | Input → Output |
| Columns | [Split Column](text_to_columns.md) (`text_to_columns`) | Input → Output |
| Clean Up | [Clean Values](cleanse.md) (`cleanse`) | Input → Output |
| Clean Up | [Replace Values](find_replace.md) (`find_replace`) | Input → Output |
| Clean Up | [Fill Missing](fill.md) (`fill`) | Input → Output |
| Clean Up | [Detect Types](auto_field.md) (`auto_field`) | Input → Output |
| Clean Up | [Convert Dates](date_time.md) (`date_time`) | Input → Output |
| Combine | [Join](join.md) (`join`) | Left, Right → Joined, Left only, Right only |
| Combine | [Lookup](lookup.md) (`lookup`) | Input, Lookup → Output |
| Combine | [Append Rows](union.md) (`union`) | Inputs (many) → Output |
| Combine | [Cross Join](append_fields.md) (`append_fields`) | Target, Source → Output |
| Group & Pivot | [Group By](summarize.md) (`summarize`) | Input → Output |
| Group & Pivot | [Running Total](running_total.md) (`running_total`) | Input → Output |
| Group & Pivot | [Pivot](cross_tab.md) (`cross_tab`) | Input → Output |
| Group & Pivot | [Unpivot](transpose.md) (`transpose`) | Input → Output |
| Group & Pivot | [Transpose](transpose_table.md) (`transpose_table`) | Input → Output |
| Group & Pivot | [Window Calculations](window.md) (`window`) | Input → Output |
| JSON | [Parse JSON](json_parse.md) (`json_parse`) | Input → Output |
| JSON | [Expand Record](unnest.md) (`unnest`) | Input → Output |
| JSON | [Expand List](explode.md) (`explode`) | Input → Output |
| JSON | [Build JSON](json_build.md) (`json_build`) | Input → Output |

Shared modules: [formats.py](formats.md) (file formats), [csv_options.py](csv_options.md) (delimited text), [records.py](records.md) (JSON records), [date_formats.py](date_formats.md) (date styles), [fields.py](fields.md) (field helpers), [join_keys.py](join_keys.md) (key matching), [aggregates.py](aggregates.md) (aggregate functions) and [conditions.py](conditions.md) (Power Query-style conditions for Filter). To add a tool, see [engine/tool.md](../engine/tool.md#adding-a-tool).
