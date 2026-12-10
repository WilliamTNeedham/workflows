# Settings schema (`engine/settings.py`)

A tool's `settings` tuple describes its configuration. The engine uses it for defaults. The UI ([config_panel.md](../ui/config_panel.md)) turns each `Setting` into an editor.

## `Setting`

| Field | Meaning |
|---|---|
| `key` | Key in the node's `config` dict. |
| `label` | Caption in the panel, and the name used in `missing_setting` messages. |
| `kind` | A `Kind` (below). |
| `default` | Value for new nodes (list kinds `COLUMNS`, `TABLE` and `CONDITIONS` always start as `[]`). |
| `choices` | Options for `CHOICE`. The stored value is the option text itself. |
| `labels` | Optional `{choice: display text}` for `CHOICE`. The editor shows the label and still stores the choice. A choice without a label is shown as is. Select, Formula, Formula for Each Column and Formula Across Rows use it for their `type` setting ([TYPE_LABELS](datatypes.md)). |
| `port` | For field pickers and expressions: which input port's schema to list. Empty means the first connected input. |
| `columns` | For `TABLE`: one `Setting` per table column. |
| `file_filter` | Qt file-dialog filter for file settings. |
| `minimum` | Lower bound for `INTEGER`. |
| `extra_fields` | For `EXPRESSION`: names the expression may use as fields besides the input's, such as Formula for Each Column's `_CurrentField_`. The editor checks and lists them like real fields. |
| `row_references` | For `EXPRESSION`: the expression may use `[Row-1:Field]`-style [row references](../formula/rows.md). The editor checks them. Formula Across Rows sets it. |
| `visible_when` | `(key, value)`: show the setting only while `config[key] == value`. `value` may also be a tuple of alternatives (`("format", ("csv", "excel"))` matches either). Filter uses it to show either its conditions or its expression. `None` means always shown. |
| `also_when` | A second `(key, value)` condition of the same form that must hold as well, for settings that depend on two things (a CSV option that also depends on another CSV option). `None` means no extra condition. |
| `suggest` | For `TEXT`: the editor offers the values the tool reports for this key in its [state](tool.md#state) (Read File lists the workbook's sheet names this way). The stored value is still free text. |
| `secret` | For `TEXT`: the editor hides the typed characters (a password field). The value is still stored in the workflow file as plain text. |

`choice_label(choice)` returns the label for a choice (or the choice itself). `visible(config)` applies `visible_when` and `also_when`. The conditions look at the stored config; the web designer also lets a tool's [state](tool.md#state) supply derived values for these keys (Read File's `format` when it is `auto`). The panel calls it again after every edit, so changing a choice shows and hides settings at once. A hidden setting keeps its value.

`initial()` returns a fresh default (a new list for list kinds, so nodes never share one). `blank_row()` returns a new table row with every column's default.

## `Kind`

| Kind | Stored as | Editor |
|---|---|---|
| `TEXT` | `str` | line edit |
| `MULTILINE` | `str` | monospace text box |
| `INTEGER` / `NUMBER` | `int` / `float` | spin box |
| `BOOLEAN` | `bool` | check box |
| `CHOICE` | `str` | drop-down |
| `FILE_OPEN` / `FILE_SAVE` | `str` path, relative to the workflow when inside its folder | line edit + Browse |
| `COLUMN` | `str` | editable drop-down of upstream fields |
| `COLUMNS` | `list[str]` | checklist of upstream fields |
| `EXPRESSION` | `str` | [expression editor](../ui/expression_editor.md) with live checking |
| `TABLE` | `list[dict]` | [table editor](../ui/table_editor.md) |
| `CONDITIONS` | `list[dict]` of [condition rows](../tools/conditions.md) | [conditions editor](../ui/conditions_editor.md) |
