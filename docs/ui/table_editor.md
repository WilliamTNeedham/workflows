# Table editor (`ui/table_editor.py`)

`TableEditor(setting, rows, columns_for)` edits a `TABLE` setting. `rows` is the node's list itself and is changed in place.

- One table column per sub-setting, with a cell editor by kind: an editable drop-down of fields (`COLUMN`), a drop-down (`CHOICE`, built by [choice_combo](choice_combo.md), so it shows labels such as *Whole number* and stores the key), a centred check box (`BOOLEAN`), a spin box (`INTEGER`) or a line edit (anything else).
- **Add**, **Remove**, **Up**, **Down** act on the current row. **Add all fields** appears when the first column is a field picker and the table has no expression column. It adds one row per input field not yet listed.
- **Expression columns** are read-only in the grid and edited in an [expression editor](expression_editor.md) below it, bound to the current row. Its field list includes fields named in the rows above the current one, which matches how Formula applies rows in order.
- After structural changes the table is rebuilt from `rows`. Every change emits `edited`.
- **Column widths** follow the table's width: check boxes are 52 px, drop-downs (`CHOICE`) get 1.4 times the share of other columns, so *Decimal number* fits, and the rest is shared equally. The widths are recomputed whenever the table is resized, so the table never needs a horizontal scroll bar. Header names are left-aligned.
- Editable field drop-downs and line edits show the **start** of their text (the cursor is at 0), so a long name is cut at its end, not its beginning.
