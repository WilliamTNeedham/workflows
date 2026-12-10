# File formats (`tools/formats.py`)

Shared by Read File and Write File.

- `READ_FORMATS` / `WRITE_FORMATS`: the choices shown in each tool. `auto` detects the format from the file extension. Excel (`.xlsx`) is read with `fastexcel` and written with `xlsxwriter`.
- `SUFFIXES`: extension → format. `.csv .tsv .txt` → csv, `.parquet .pq` → parquet, `.jsonl .ndjson` → json lines, `.json` → json, `.arrow .ipc .feather` → arrow, `.xlsx .xls` → excel.
- `READ_FILTER` / `WRITE_FILTER`: file-dialog filters.
- `detect(path, chosen)`: returns the chosen format, or detects it with `auto`. An unknown extension raises `unknown_format`.
- `delimiter(value, path)`: the one-character CSV separator. `\t` or `tab` means tab, and a `.tsv` path with the default `,` switches to tab automatically.
