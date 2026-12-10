# CSV options (`tools/csv_options.py`)

The delimited-text settings and reader shared by [Read File](input_data.md) (CSV files) and [Enter Data](text_input.md) (typed or pasted text).

## Settings

`ALL` holds every setting, in panel order:

| Setting | Key | Default | Notes |
|---|---|---|---|
| Delimiter | `delimiter` | Detect automatically | Comma, Semicolon, Tab, Pipe, Space, Colon or Custom. **Detect** looks at the first 20 non-blank lines (after skipped and comment lines, with quoted text removed) and picks the one of `,` `;` tab `|` that appears the same number of times on every line, else the most frequent. |
| Custom delimiter | `custom_delimiter` | (empty) | Custom only. One character; `\t` or `tab` mean a tab. |
| First row has column names | `header` | on | Off names the columns `column_1`, `column_2`, … |
| Skip rows at the top | `skip_rows` | 0 | Lines dropped before the column names. |
| Skip rows after the column names | `skip_after_header` | 0 | |
| Quote character | `quote` | Double quote | Double, Single or None. |
| File encoding | `encoding` | Unicode (UTF-8) | Also UTF-8 replacing invalid characters, Windows-1252, ISO 8859-1 and -15, Windows-1250 and -1251, UTF-16, Shift JIS, GB18030, Big5, EUC-KR, code page 437 and Mac Roman. Other encodings are decoded in Python (invalid bytes replaced) and handed to Polars as UTF-8, so the file is read whole rather than scanned. |
| Numbers use a comma as the decimal mark | `decimal_comma` | off | `1,5` reads as 1.5. Needs a delimiter other than comma (`decimal_comma_delimiter`). |
| Ignore lines starting with | `comment` | (empty) | Comment prefix such as `#`. |
| Treat these values as missing | `null_values` | (empty) | One per line, such as `NA` or `-`. |
| Detect column types | `detect_types` | on | Off reads every column as text. |
| Detect dates | `parse_dates` | on | Shown only while detecting types (`also_when`). |
| Rows used to detect types | `infer_length` | 10,000 | 0 = every row. |
| Drop extra values in rows that are too long | `truncate_ragged` | off | Off stops the read on a ragged row. |
| Turn values that do not fit their type into missing values | `ignore_errors` | off | |
| Column types | `types` | (none) | Rows of Column + Type (friendly type names) that replace detection for those columns. |

## Functions

- `settings(csv, wide, text_only)`: the settings to put in a tool. `csv` is the `visible_when` condition for CSV-only settings (Read File shows them only while the format is CSV); `wide` is the condition for `header`, `skip_rows` and `infer_length`, which Read File also uses for Excel. A setting that already has its own `visible_when` keeps it as `also_when`. `text_only` keeps only what makes sense for typed text (Enter Data).
- `option(config, key)`: a setting's value, or its default when the tool does not have that setting.
- `scan(source, config)`: a lazy frame from a path or bytes with every option applied.
- `separator`, `sniff`, `null_markers`, `overrides`, `codec_of`, `sample_text`: the steps of `scan`.

## Errors

`bad_delimiter` (a custom delimiter that is not one character), `decimal_comma_delimiter`, `unknown_encoding`, `unknown_type`.
