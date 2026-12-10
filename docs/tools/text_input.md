# Enter Data (`tools/text_input.py`, key `text_input`)

A small table typed or pasted into the workflow as delimited text. Useful for lookup lists, test data and parameters. Output: **Output**.

| Setting | Default |
|---|---|
| Data (one row per line, first row = column names) | `Name,Value` with two example rows. |

It also has the [CSV options](csv_options.md) that make sense for typed text: Delimiter (detected by default, so text copied from Excel, which is tab separated, works as is), Custom delimiter, First row has column names, Quote character, Treat these values as missing, Detect column types, Detect dates, Column types, and Numbers use a comma as the decimal mark.

The text is stored in the `.flow` file. An empty text box raises `missing_setting`.
