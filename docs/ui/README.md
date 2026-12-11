# Designer UI (`src/workflow/ui`)

A PySide6 (Qt 6) desktop app, styled after Microsoft Fabric (light theme) and VS Code (dark theme). The engine is used only through `executor`, `Workflow` and the tool registry.

```
┌ File Edit View Workflow ─────────────────────────────────────────────────┐
│ New · Open · Save │ Undo · Redo │ ▶ Run · ▶| Run to here     ◐ Theme │
├ TOOLS ──────────┬──────────────────────────────────────┬ PROPERTIES ─────┤
│ search          │  Canvas: cards, ports, wires         │ name, settings  │
│ IN/OUT          │                                      │ (generated),    │
│ PREPARATION …   │                                      │ condition cards │
├ (no title) ──────┴──────────────────────────────────────┴ [port ▾] ✕ ────┤
│ Data: just the grid, with ▾ column menus and ⇔ expand icons              │
│ [Data] [Messages]                          Preview · 500 rows · 8 columns│
└──────────────────────────────────────────────────────────────────────────┘
```

| Module | Role |
|---|---|
| [app.py](app.md) | Creates the `QApplication`, sets the font and window icon, shows the window |
| [main_window.py](main_window.md) | Owns the document, docks, actions, theme, live preview, runs, result cache, undo history, clipboard and column actions |
| [history.py](history.md) | Undo/redo snapshots of the workflow |
| [theme.py](theme.md) | Loads the light/dark themes, the stylesheet and the icons from `assets/` |
| [canvas.py](canvas.md) | Scene, view, node cards, ports and wires |
| [palette.py](palette.md) | Searchable, collapsible tool list with category-coloured icon tiles. Drag a tool out, or double-click it, to add it. |
| [config_panel.py](config_panel.md) | Builds the Properties form from a tool's `settings` |
| [table_editor.py](table_editor.md) | Editor for `TABLE` settings |
| [choice_combo.py](choice_combo.md) | Drop-down for `CHOICE` settings that shows friendly labels and stores keys |
| [expression_editor.py](expression_editor.md) | Formula text box with live checking |
| [conditions_editor.py](conditions_editor.md) | Power Query-style condition cards for `CONDITIONS` settings |
| [condition_widgets.py](condition_widgets.md) | Operator and value editors for one condition, and the value popup |
| [value_list.py](value_list.md) | Searchable checklist of a column's distinct values |
| [results.py](results.md) | The data grid (preview or run output) and nothing else; state text goes to the status bar |
| [messages_panel.py](messages_panel.md) | The Messages dock: level, tool and text of the last run's messages |
| [preview_header.py](preview_header.md) | Grid header with a ▾ menu button per column, an expand icon on nested columns, double-click rename and a type menu |
| [name_editor.py](name_editor.md) | Inline box for renaming a column in the grid header |
| [column_menu.py](column_menu.md) | Sort, rename, type, transform, duplicate, remove, fill, filter, duplicates, replace, split, group, unpivot popup for a column, and the request types it sends |
| [transforms.py](transforms.md) | The formulas behind the column menu's Transform submenu, by column type |
| [expand_menu.py](expand_menu.md) | What the expand icon opens: a key checklist for records, a menu for lists |
| [filter_dialog.py](filter_dialog.md) | Power Query's "Filter rows" dialog |
| [popup.py](popup.md) | Keeps popups on screen, opening them upward when there's no room below |
| [frame_model.py](frame_model.md) | Qt table model over a Polars DataFrame, showing records and lists as JSON |
| [runner.py](runner.md) | Runs and previews on worker threads |

## Ownership

The `CanvasScene` holds the one live `Workflow`. Canvas items, the Properties panel and column actions edit its `Node` objects directly. Runs and previews each take a deep copy to a worker thread and return their result through a queued Qt signal. The [result cache](../engine/cache.md) they read is immutable. The window owns the current one and replaces it after each run. Nothing mutable is shared between threads, so there are no locks.

`__init__.py` holds only the doc pointer.
