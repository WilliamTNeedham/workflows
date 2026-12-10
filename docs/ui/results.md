# Data panel (`ui/results.py`)

`ResultsPanel(theme, values_for)` is the grid of the selected tool's data, and nothing else: no title, tabs, tool name or row count above it. `values_for(node, port, field)` returns a column's distinct values for the column menu.

It fills the **Data** dock ([main_window.md](main_window.md#panels)). Everything that used to sit above the grid has moved:

| Was | Now |
|---|---|
| "Preview · first 500 rows · 8 columns", "full run", "Loading preview…" | A label at the right of the window's status bar. The panel emits `state_changed(text)` and keeps the text in `state_text`. |
| The output-port picker (`ports`, a combo box) | The right end of the Data dock's title bar, shown only when the tool has several outputs (Filter's True/False, Join, Unique…). The panel owns the combo box; the main window places it. |
| Empty, loading and error messages | Centred in the grid area (below). |
| The Messages tab | Its own dock, see [messages_panel.md](messages_panel.md). |

The state text is:

- `Preview · first 500 rows · 8 columns`: a live preview that was cut off at the limit;
- `Preview · 12 rows · 3 columns`: a live preview of the whole output;
- `1,616 rows · 8 columns · full run`: the output of the last run;
- `Loading preview…` while a preview is being computed. When a problem came with frames (a warning, or an upstream message), ` · ` and the problem text follow the counts.

## Grid and notices

A `QStackedLayout` swaps two pages: the grid (a [FrameModel](frame_model.md) in a `QTableView` with a [PreviewHeader](preview_header.md)) and `notice`, a centred, wrapped, selectable label. The notice is muted for "Select a tool to preview its data.", "Loading preview…" and "No data to show.", and red (`invalid`) when the tool produced no data and there is a problem: the tool's own error, or the upstream cause prefixed with "Upstream: ".

The grid has no grid lines, 28 px rows, alternating row colours and per-pixel scrolling.

Changing the selected node resets the grid. Refreshing the same node keeps the chosen port, and while the same node reloads its old grid stays on screen until the new data arrives.

| Method | Shows |
|---|---|
| `show_empty(text)` | the notice, with no state text |
| `show_loading(node, tool)` | the state text "Loading preview…", and, for a different node than the one shown, the centred notice |
| `show_frames(node, tool, frames, full, limit, problem)` | a preview (`full=False`) or a run's output |
| `show_port(index)` | another output of the same node |
| `prefer(port)` | the port to show when the next frames arrive, if the user hasn't chosen one for that node. The main window uses it so Keep duplicates shows the Duplicates output. |

## Column menus and shortcuts

The header's ▾ buttons open a [ColumnMenu](column_menu.md) for that column of the current output. The menu's choice is passed on as `column_action(node, port, request)`, and [main_window.md](main_window.md#column-actions) applies it.

The header also gives shortcuts that go through the same `column_action`:

- **Double-click a column name** to rename it in place. The header emits `rename_requested(section, name)`, and `rename_field` sends a `RenameRequest`. The column menu's **Rename…** starts the same inline edit (`header.start_rename(section)`).
- **Click the type icon** at the left of a column name for a menu of [types](../engine/datatypes.md). `open_types` builds it with `type_menu`, and a choice sends a `TypeRequest`.
- **Click the expand icon** (below).

For an Output tool the grid shows the data it writes, without column menus or expand icons.

## Expanding nested columns

The header shows an expand icon (⇔) left of the ▾ for record, list and JSON-text columns. Clicking it emits `expand_requested(section, point)`, and `open_expand` reacts by the column's kind (`FrameModel.expand_kind`):

| Column | Opens | Sends |
|---|---|---|
| Record (struct) | an [ExpandMenu](expand_menu.md): a checklist of the record's keys and a prefix option | `ExpandRequest` |
| List or array | a [menu](expand_menu.md): Expand to new rows, Extract values…, Count items | `ExplodeRequest` or `FormulaRequest` |
| JSON text | nothing: it acts at once | `ParseJsonRequest` |

After a JSON parse the column is a record or list with its own expand icon, which is the Power Query flow: parse, then expand.

## Column widths

`fit_headers()` runs after each frame is shown. Every column starts at `DEFAULT_COLUMN_WIDTH` (150 px) and widens to fit its name, the type icon and the two header buttons (the name's width plus `HEADER_EXTRA`, 104 px), up to `MAX_COLUMN_WIDTH` (360 px). A longer name is cut at the edge.
