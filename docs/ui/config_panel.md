# Properties panel (`ui/config_panel.py`)

`ConfigPanel(theme)` (a scroll area) shows a form for the selected node. It is rebuilt each time the selection changes, and when the theme changes.

`show_node(node, tool, schemas, base_dir, values_for)`:

1. With no node, it shows a short how-to.
2. It writes every missing setting's default into `node.config`, so saved files are explicit.
3. Header: the tool's category-coloured icon tile (`tile_pixmap`, 34 px, sharp at the screen's device pixel ratio, see [theme.md](theme.md)), its name and its summary, then a hairline. Then **Name**, which edits `node.note` (the title shown on the canvas card).
4. If the tool has inputs but no input schema is known yet (not connected, or the upstream is broken), it says that field lists will fill once an input is connected.
5. Each setting gets its own section: a caption and an editor, chosen by `Kind` (see [settings.md](../engine/settings.md)). Check boxes carry their own caption. A section is hidden while its setting's `visible_when` doesn't hold. Each section is added to the form before its visibility is set: a widget made visible while it has no parent becomes a window of its own and would flash up on every click.

Every edit writes straight into `node.config` and emits `changed`. After each edit the sections' visibility is checked again, so choosing "Expression" in Filter's "Filter with" swaps the condition cards for the formula box at once.

| Helper | Gives |
|---|---|
| `schema_for(port)` | `{field: dtype}` from that port's input schemas (all wires, first type wins). An empty port means the first connected input. |
| `columns_for(port)` | the field names of `schema_for(port)` |
| `focus_name()` | gives the Name box keyboard focus with its text selected, so typing replaces the name. The main window calls it for F2 and the card menu's Rename…. |

`values_for(port, field)` is passed in by the main window and returns an input column's distinct values. The [conditions editor](conditions_editor.md) uses it for "Choose values…".

## Editors

- `CHOICE` settings use [choice_combo](choice_combo.md): the drop-down shows each choice's friendly label (for example *Decimal number* for `Float64`) and stores the choice's own key.
- `COLUMN` drop-downs show the start of the field name (the cursor is at 0), so long names are never cut at their beginning.
- `COLUMNS` fields are checklists. Fields that are selected but no longer in the input are still listed, so a selection is never lost silently.
- `CONDITIONS` uses [ConditionsEditor](conditions_editor.md) with the port's schema.
- `TABLE` uses [TableEditor](table_editor.md) and `EXPRESSION` uses [ExpressionEditor](expression_editor.md). The expression editor gets the input's fields plus the setting's `extra_fields` (Formula for Each Column's `_CurrentField_`), and the setting's `row_references` flag.
- **`FileField`**: a line edit with a Browse… button. It opens an Open or Save dialog depending on the setting, and stores the chosen path relative to the workflow's folder when the file is inside it, so workflows can be moved together with their data.
