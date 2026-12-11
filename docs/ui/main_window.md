# Main window (`ui/main_window.py`)

`MainWindow(path=None, settings=None)` holds the canvas as its central widget and four docks: **Tools** (left), **Properties** (right), and **Data** and **Messages** (bottom, tabbed together). The window is laid out as cards on the grey window background: the canvas sits in a rounded `canvasCard` frame and every dock's content in a rounded `dockBody` frame (`card(widget, name, inset, top)`), with 6 px gutters between them (`PANEL_GUTTER`, `CANVAS_INSET`, `DOCK_INSET`). Each dock has its own title bar: a semibold sentence-case name (Tools, Properties) and a ✕ button. The Data and Messages docks' title bars have **no name**: they are slim bars holding only ✕ (and, for Data, the output-port picker, shown when the tool has several outputs). They still drag and float like the others, and the panels are still called **Data** and **Messages** in View → Panels and on their tabs, which is where their names show.

## Panels

- Drag a panel by its title to dock it on another side, beside or tabbed with another panel (nesting is on), or drop it outside the window to float it. Double-clicking the title floats or re-docks it. The splitters between panels resize them.
- Data and Messages share the bottom area as tabs, shown **below** the panel (like VS Code's bottom panel), so nothing but the grid sits above the data. When a run ends with errors, `show_messages()` shows and raises the Messages dock (the Data dock stays one click away).
- ✕ closes a panel. **View → Panels** lists each panel with a tick, to show or hide it again. **View → Reset layout** puts every panel back where it started.
- The layout is saved in `settings` (`layout`, Qt's `saveState`) when the window closes and restored at the next start. The layout is saved with `LAYOUT_VERSION` (now 2), so layouts saved by older versions, which had three docks, are ignored. `default_layout` is the layout built at startup, before any saved one is applied, and is what Reset layout restores. `settings` is the `QSettings` the theme choice is kept in. It defaults to the user's settings (`Workflow` / `Designer`), and tests pass an ini file.

## State

| Field | Holds |
|---|---|
| `path`, `dirty` | the open file (or `None`) and unsaved changes |
| `theme` | the current [Theme](theme.md) |
| `result` | the last `RunResult`, cleared by any structural edit |
| `job` | the run in progress |
| `previews`, `ticket` | preview jobs in flight, and the number of the latest one |
| `selected` | the selected node id |
| `cache` | the current [result cache](../engine/cache.md), replaced after each run, emptied when another workflow is opened |
| `history`, `saved` | the [undo history](history.md), and the snapshot that was last saved |

`context()` is `Context(folder of the file, or the current folder)`. Relative paths in tools resolve against it, the same as in a headless run.

## Actions

| Where | Action | Shortcut |
|---|---|---|
| File, toolbar | New, Open…, Save | standard keys |
| File | Save As…, Exit | standard keys |
| Edit, toolbar | Undo, Redo | Ctrl+Z; Ctrl+Y or Ctrl+Shift+Z |
| Edit | Cut, Copy, Paste | Ctrl+X, Ctrl+C, Ctrl+V |
| Edit | Duplicate | Ctrl+D |
| Edit | Delete | Delete |
| Edit | Rename… (the selected tool) | F2 |
| Edit | Select all | Ctrl+A |
| Edit | Zoom to fit | Ctrl+0 |
| View | Light theme, Dark theme | |
| Workflow | Run (blue icon) | F5, Ctrl+R |
| toolbar | Run (accent button) | |
| Workflow, toolbar | Run to here (needs a selected tool) | Shift+F5 |
| Workflow | Clear cached results | |
| toolbar (right) | Theme: switches to the other theme | |

`action(text, shortcuts, slot, icon, tone)` makes each action and registers its icon for re-theming. Every File, Edit and Workflow menu entry has an icon (`canvas_action` takes one too), so the icon column is never half empty. Run is two actions: `run_action` on the toolbar (white icon on the accent button) and `run_menu_action` in the Workflow menu (accent icon, and the shortcuts); `set_runnable(enabled)` keeps both in step. The status bar has no size grip. `update_actions()` enables Undo while there is anything to undo (including an edit not yet recorded), Redo while there is anything to redo, and Run to here while a tool is selected and nothing is running.

The cut, copy, paste, duplicate, delete, select-all and zoom shortcuts apply while the canvas has focus, so Ctrl+C or Delete inside a text box or the grid act there. Undo and redo are window-wide. A focused text box still handles its own Ctrl+Z first, so typing is undone letter by letter before workflow edits are.

Right-clicking the canvas, or pressing a card's ⋯ button, opens a menu (`show_canvas_menu`). On a tool it offers Run to here (for that tool), Rename…, Cut, Copy, Duplicate and Delete. On empty canvas it offers Paste (at the click), Select all and Zoom to fit. Every entry has the same icon as in the Edit menu.

## Themes

`apply_theme(name)` sets the application palette and stylesheet, re-icons the toolbar actions (the toolbar's Run icon in `accent_fg`, the menu's in `accent`), ticks the View menu entry, and passes the theme to the scene, palette, Data panel, Messages panel and Properties panel. It saves the name in `settings`. `toggle_theme()` moves to the next name in `THEME_NAMES`.

## Live preview

- **Selecting a tool** asks `executor.input_schemas` for its input fields and rebuilds the Properties panel. It then calls `refresh_data()` straight away.
- **`refresh_data()`**: if the last run has frames for the node, it shows them ("full run"). Otherwise it shows "Loading preview…" (in the status bar, and centred in the grid area when the node changed) and starts a `PreviewJob` on a copy of the workflow, with a new ticket number.
- **`on_preview(ticket, preview)`** ignores any result whose ticket isn't the latest, or whose node is no longer selected. Slow previews therefore never overwrite newer ones. Otherwise it shows the frames and the preview's `error()`.
- **Status bar**: `state_label` is a permanent label at the right end of the status bar. It shows the Data panel's `state_changed` text (row and column counts, `Preview`, `full run`, `Loading preview…`). Temporary messages ("Running…", "Saved …") appear at the left as before.
- **Edits**: `on_edited(structural)` marks the document dirty, which adds ● to the title. A structural edit also drops the run result and the card badges, then restarts a 350 ms timer that refreshes the preview. Typing a value therefore refreshes once you pause, not on every key.

## Column actions

The Data panel emits `column_action(node, port, request)` when a column menu choice is made. `apply_column_action` turns it into a step, like Power Query's applied steps:

| Request | Selected output is… | Result |
|---|---|---|
| `FilterRequest` | the **True** output of a Filter in Conditions mode, and the request has no Or | The conditions are **appended** to that Filter, joined with And. Rows with a blank field are dropped first. |
| `FilterRequest` | anything else | A new Filter named **Filtered rows** is inserted after the output, in Conditions mode. Downstream tools are rewired to its True output. |
| `SortRequest` | the output of a Sort | The field is **added** as the last sort key (replacing an existing key on the same field). |
| `SortRequest` | anything else | A new Sort named **Sorted rows** is inserted after the output. |
| `RenameRequest`, `TypeRequest`, `RemoveRequest` | the output of a Select | The change is **merged** into that Select (`apply_select`, below). |
| `RenameRequest`, `TypeRequest`, `RemoveRequest` | anything else | A new Select is inserted, listing just that field, named **Renamed columns**, **Changed type**, **Removed columns** or **Removed other columns**. It keeps unlisted fields, except for Remove other columns. |
| `FillRequest` | the output of a Fill filling the same way (down or up) | The field is **added** to its fields. A Fill with no fields ticked already fills every field. |
| `FillRequest` | anything else | A new Fill named **Filled down** or **Filled up** is inserted, for that field. |
| `FormulaRequest` | the output of a Formula | A row `{field: output or field, type, expression}` is **appended** to its formulas (blank rows are dropped first). Formula rows run in order, so a later row sees an earlier one. |
| `FormulaRequest` | anything else | A new Formula with that one row is inserted, named **Transformed columns**, or **Duplicated column** when the request has a separate `output`. |
| `ExpandRequest` | any | An Expand Record (`unnest`) step named **Expanded <field>** with `fields=[field]`, `keys` (one per line, empty meaning every key), `prefix` and separator `.`. |
| `ExplodeRequest` | any | An Expand List step named **Expanded <field> to rows** with `fields=[field]`. |
| `ParseJsonRequest` | any | A Parse JSON step named **Parsed JSON** with `field` and the result *Replace with the nested value*, so the column becomes a record or list with its own expand icon. |
| `DuplicatesRequest` | any | A Unique step on `[field]`, named **Removed duplicates** or **Kept duplicates**. Downstream tools are rewired to its Unique output, or its Duplicates output for Keep duplicates, and the Data panel shows that output (`results.prefer`). |
| `ReplaceRequest` | any | A Replace Values step named **Replaced values** on `[field]`. It is selected for the user to fill in *Find* and *Replace with*; until then it reports that *Find* is missing. |
| `SplitRequest` | any | A Split Column step named **Split column** with the field and delimiter `,`, selected so the user can adjust it. |
| `GroupRequest` | any | A Group By step named **Grouped rows**: Group By the field, plus a Count named *Count* (*Rows* if the field is itself called Count). |
| `UnpivotRequest` | any | An Unpivot step named **Unpivoted other columns** with the field as its only key, so every other column becomes Name/Value rows. |

`apply_select` finds the Select row whose output name (its *Rename to*, or else its field) is the column, among kept rows. If there is none, the column came through as an unlisted field, so a row for it is added. Then `change_row` sets that row's *Rename to* (cleared when the new name is the original field name), its *Type*, or unticks *Keep*. Remove other columns instead ticks only that row, unticks every other row, and turns off *Keep fields that are not listed*.

Inserting uses `scene.insert_after` with the scene's signals blocked, then marks one structural edit and selects the new step, so the grid immediately previews the filtered or sorted data. Merging repaints the node and reselects it.

## Distinct values

- `output_values(node, port, field)` calls `executor.distinct_values` with a wait cursor. The column menu uses it for the grid's output.
- `input_values(node, port, field)` finds the output wired into that input port and asks for its values. The conditions editor uses it, because a Filter's conditions are about its input.

Either returns `([], False)` if the values can't be read.

## Undo and redo

Every edit (`on_edited`, including moves) restarts a 400 ms timer. When it fires, `commit_history()` records a [snapshot](history.md) if the workflow changed. A burst of edits, such as typing a value or dragging a tool, becomes one undo step. `undo()` and `redo()` first commit any pending edit, then take a snapshot from the history and `apply_state` it:

- the canvas is rebuilt from the snapshot (the zoom and scroll position stay);
- the run result is dropped, but the cache is kept, so unchanged tools are still reused;
- the previously selected tool is selected again if it still exists;
- `dirty` is set by comparing with the last saved snapshot, so undoing back to the saved state clears ●.

Opening or creating a workflow resets the history. Saving records the saved snapshot.

## Clipboard

- **Copy** puts a [fragment](../engine/workflow.md#fragments) of the selected tools on the clipboard, as `application/x-workflow-fragment` data and as plain JSON text. Tools can then be pasted into another workflow, or another Workflow window, or the text can be pasted into a chat or a file.
- **Paste** reads that data (or JSON text that is a fragment). It places the tools with their top-left corner at the mouse when the mouse is over the canvas, otherwise in the middle of the view. Anything else on the clipboard gives a "does not hold workflow tools" note in the status bar.
- **Cut** copies, then deletes.

## Running and files

- **Run** disables the Run button and sends `RunJob(workflow.copy(), context, scope, cache)` to the global thread pool. When it finishes, the window takes the new cache and updates the badges, messages, data grid and status bar ("Ran 11 tools in 0.03s; 8 reused from the last run."). The Data panel shows full results until the next structural edit.
- **Run to here** (`run_workflow(node)`) runs only that tool and everything before it. Write File tools further on don't write. Tools after it keep showing previews, which now start from the cached results.
- **Clear cached results** empties the cache, so the next run recomputes everything. Use it after something changed that Workflow can't see (see [cache.md](../engine/cache.md#what-gets-cached)).
- Field lists (`input_schemas`), previews and value lists all get the current cache.
- **Save** writes `.flow` JSON and sets the workflow name to the file name without its extension. Save As adds `.flow` when the name has no extension.
- New, Open and closing the window ask whether to save unsaved changes.
- Opening or creating a workflow calls `view.fit()`.
- Double-clicking a message in the Messages panel selects its tool. After a run, `on_finished` fills the Messages panel and, when any tool failed, raises its dock.

## Renaming tools

F2, and **Rename…** in a card's menu (right-click or its ⋯ button), call `rename_selected`, which needs a selected tool. It shows and raises the Properties dock and calls `config.focus_name()`, which focuses the Name box with its text selected. Typing edits `node.note` straight away, so the card's title, the Properties header and the Messages panel's Tool column follow. There is no editor on the card itself, so double-clicking and dragging cards never interfere. (The column headers in the grid still rename in place, see [name_editor.md](name_editor.md).)
