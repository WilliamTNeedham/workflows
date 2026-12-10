# Read File (`tools/input_data.py`, key `input`)

Reads one file, several files by pattern, a whole folder, or a file at a web address. Output: **Output**.

## Settings

| Setting | Default | Shown for | Notes |
|---|---|---|---|
| File, folder or web address (wildcards such as * allowed) | (none) | always | Required. Relative paths resolve against the workflow's folder. See [Many files](#many-files). |
| Format | Automatic | always | See [formats.md](formats.md). Automatic goes by the file extension. |
| Include files in subfolders | off | a folder or pattern | |
| Sheet (empty = first sheet) | (empty) | Excel, not reading all sheets | Suggests the workbook's sheet names. A missing sheet gives `missing_sheet`. |
| Read all sheets and stack them | off | Excel | Every sheet is read and the sheets are appended by column name; empty sheets are skipped. |
| Sheet name column (empty = none) | `Sheet` | Excel, reading all sheets | A first column holding each row's sheet name. |
| Excel table (empty = the whole sheet) | (empty) | Excel | Reads a named Excel table instead of a sheet; suggests the workbook's tables. A missing table gives `missing_table`. |
| CSV options | | CSV | Every setting in [csv_options.md](csv_options.md): delimiter, quotes, encoding, comments, missing values, types and more. |
| First row has column names, Skip rows at the top, Detect column types | on, 0, on | CSV and Excel | From the CSV options, also used for Excel. |
| Rows used to detect types | 10,000 | CSV, Excel, JSON Lines | 0 = every row. |
| Columns to read (for example A:F, empty = all) | (empty) | Excel | Letters and ranges separated by commas, e.g. `A:C, F`. Anything else gives `bad_range`. |
| Records path (empty = the whole file) | (empty) | JSON | Where the records are in the document, as in [records.md](records.md), e.g. `data.items`. Nothing at that path gives `missing_records`. |
| Read key=value folder names as columns | off | Parquet | Hive partitioning: `year=2024/month=1/part.parquet` adds `year` and `month` columns. |
| Read only the first rows (0 = all) | 0 | always | |
| Add a column with the file name | off | always | |
| File name column | `File` | adding the file name | The first column, holding each row's file name (without its folder). |

## Many files

- **A folder** reads every file in it (and in subfolders when ticked). Files starting with `~$` or `.` (Office lock files, hidden files) are skipped.
- **A pattern** with `*`, `?` or `[...]`, such as `sales/*.csv` or `2024-??.xlsx`, reads every matching file. With subfolders ticked the file-name part is matched in every folder below.
- The files are read in name order and appended by column name, as [Append Rows](union.md) does; types are widened to fit. Add the file name column to tell them apart.
- With Format = Automatic every file must be one known format: a folder holding both CSV and Excel files gives `mixed_formats`. Choosing a format reads only the files of that format in a folder. Nothing to read gives `no_files`.

## Web addresses

A `http://` or `https://` address is downloaded (60 seconds at most) and read like a file; the format comes from the end of the address unless chosen. Errors: `network_error`, `http_error`. For APIs that need headers, paging or sign-in, use [Web API](api_input.md).

## How files are read

CSV, Parquet, JSON Lines and Arrow are **scanned lazily**, so later filters and column selection are pushed down into the read. JSON and Excel are read eagerly, as are CSV files in an encoding other than UTF-8.

**JSON files** (`.json`) hold one array of objects (or a single object, which becomes one row), and the structure is inferred from **every** record, so a key that only appears late is still a column. Nested objects stay record fields and arrays stay list fields. **JSON Lines** files (`.jsonl`, `.ndjson`, one object per line) infer their structure from the rows used to detect types. Use [Expand Record](unnest.md), [Expand List](explode.md) and the `Field`, `JsonGet` and `List…` formula functions to flatten them.

## Planning help

`state` (see [tool.md](../engine/tool.md)) runs while the settings are edited. It tells the panel whether the path names one file or many (which shows **Include files in subfolders**), sets Format to the detected format so the right options appear, and lists the sheets and tables of an Excel file as suggestions.

`fingerprint` returns each file's absolute path, modification time and size, so a changed file is read again instead of being reused from the [cache](../engine/cache.md). Web addresses are not fingerprinted.

Errors: `missing_setting` (no path), `file_not_found`, `no_files`, `mixed_formats`, `unknown_format`, `missing_sheet`, `missing_table`, `bad_range`, `missing_records`, `bad_json`, and the CSV option errors. Excel is read with the `fastexcel` package, a project dependency. `format_needs_package` appears only if it is missing from the environment.
