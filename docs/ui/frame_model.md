# Frame model (`ui/frame_model.py`)

`FrameModel(theme)` is a `QAbstractTableModel` over a Polars `DataFrame`. Qt asks only for visible cells, so large frames display instantly. Each cell is read from the column `Series` when it is drawn.

- Nulls show as `null` in the theme's `null_text` colour.
- Numbers are right-aligned. Floats are rounded to 9 decimals **for display only** (`4005.2`, not `4005.200000000001`).
- The header tooltip is `name · type`. Row headers count from 1.
- Column headers show the field name with its type icon (`ABC`, `123`, `1.2`, `{}` for records, a list icon for lists, calendar, toggle; see `type_icon_name` in [theme.md](theme.md)).
- `name(section)` and `dtype(section)` give a column's name and Polars type, for the [column menu](column_menu.md).
- `set_frame(frame)` swaps the data with a model reset. `set_theme(theme)` redraws with the new colours and icons.

## Nested columns

Record (struct), list and array columns, and text columns that hold JSON, show as JSON instead of Python text.

- **Display**: compact JSON (`json.dumps` with `ensure_ascii=False` and `default=str`, so dates and other values become text), cut at 200 characters with `…`, in the theme's `text_muted` colour. A null shows as `null` in the `null_text` colour. Cells of nested columns are converted one at a time as they are drawn.
- **Tooltip**: the same value as indented JSON, cut at 1,200 characters. For a JSON-text cell it is the parsed text re-indented, or the raw text when it does not parse.
- **JSON-text detection**: a String column counts as JSON when the first 20 non-empty values among its first 1,000 rows, trimmed, all start with `{` or `[`. The cell text is shown as it is, on one line.
- `expand_kind(section)` is the column's `Nested` kind (`RECORD`, `LIST` or `JSON`), or `None` for any other column. It is worked out when the frame is set. The [header](preview_header.md) uses it to show the expand icon.
