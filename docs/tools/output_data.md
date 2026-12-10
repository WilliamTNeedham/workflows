# Write File (`tools/output_data.py`, key `output`)

Writes its input to a file. Input: **Input**. It has no outputs. It is a sink tool (`sink_port = "in"`), so the results panel shows the data that was written.

## Settings for every format

| Setting | Default | Notes |
|---|---|---|
| File | (none) | Required. Relative to the workflow's folder. Missing folders are created. |
| Format | Automatic | CSV, Parquet, JSON Lines, JSON, Arrow or Excel (`.xlsx`); Automatic goes by the extension ([formats.md](formats.md)). |
| If the file already exists | Replace the file | **Add to the end of the file (CSV and JSON Lines)**: rows are appended; a CSV file that already has rows gets no second header. Other formats give `append_unsupported`. **Stop with an error** gives `file_exists`. |
| Write a separate file for each value of (empty = one file) | (empty) | One file per distinct value of this field, named `<name>_<value><ext>`, e.g. `sales_North.csv`. Characters not allowed in file names become `_`, and an empty value is written as `(blank)`. |

## CSV

| Setting | Default | Notes |
|---|---|---|
| Delimiter | Comma | Comma, Semicolon, Tab, Pipe, Space, Colon or Custom. A `.tsv` file with Comma chosen gets tabs. |
| Custom delimiter | (empty) | Custom only. One character (`bad_delimiter`). |
| First row has column names | on | Also used for Excel. |
| Put quotes around values | Only when needed | Or Around every value, Around text and dates, not numbers, Never. |
| File encoding | Unicode (UTF-8) | Also UTF-8 with byte order mark (so Excel opens it correctly), Windows-1252, ISO 8859-1, UTF-16. A character the encoding cannot hold gives `encode_failed`. |
| Line endings | Unix (LF) | Or Windows (CR LF). |
| Write missing values as | (empty) | e.g. `NULL` or `NA`. |
| Date format / Date/time format / Time format | (empty = ISO) | [chrono formats](https://docs.rs/chrono/latest/chrono/format/strftime/index.html) such as `%d/%m/%Y`. |
| Write a comma as the decimal mark | off | Needs a delimiter other than comma (`decimal_comma_delimiter`). |
| Decimal places for numbers (-1 = as stored) | -1 | Rounds decimal numbers as written. Also used for Excel, as a number format. |
| Compression | None | Gzip or Zstandard; also for JSON Lines. Only with a UTF-8 encoding (`unsupported_combination`). The file name is used as given, so add `.gz` or `.zst` yourself. |

## Excel

| Setting | Default | Notes |
|---|---|---|
| Sheet name | `Sheet1` | The whole file is replaced. |
| Format as table | None | Light, Medium or Dark table (needs column names). A table has its own filter buttons. |
| Fit column widths to the content | off | |
| Keep the first row visible when scrolling | off | Freezes the header row. |
| Add filter buttons to the first row | on | |

Column names are bold. Excel files are written with the `xlsxwriter` package.

## Parquet, Arrow and JSON

| Setting | Default | Notes |
|---|---|---|
| Compression (Parquet) | Zstandard | Or Snappy, LZ4, Gzip, Brotli, None. |
| Compression level (0 = default) | 0 | Parquet only, for Zstandard, Gzip and Brotli. |
| Rows per row group (0 = default) | 0 | Parquet only. |
| Compression (Arrow) | None | Or LZ4, Zstandard. |
| Indent the JSON so it is easy to read | off | JSON only. |

## How it runs

`build` validates the path, format and option combinations while planning, so mistakes show before anything runs. `sink` writes once the data has been computed and reports `written` with the row count and the full path (with `*` in place of the value when splitting). A replaced file is written to `<name>.part` first and renamed when complete, so a failed write never leaves half a file. `state` sets Format from the file's extension while the settings are edited, so the right options show.

Errors: `missing_setting`, `missing_column`, `append_unsupported`, `file_exists`, `bad_delimiter`, `decimal_comma_delimiter`, `unsupported_combination`, `encode_failed`, `unknown_format`, `write_failed`.
