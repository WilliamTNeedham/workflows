# Filter rows dialog (`ui/filter_dialog.py`)

`FilterDialog(parent, field, dtype, operator, values)` is Power Query's basic **Filter rows** dialog. The [column menu](column_menu.md) opens it from its "Text filters" / "Number filters" / "Date filters" submenu, with the chosen operator already selected.

```
Filter rows
Keep rows where 'quantity'
[ is greater than        ▾ ]
[ 30                     ▾ ]
(•) And  ( ) Or
[                        ▾ ]   ← optional second condition
                  [ OK ] [ Cancel ]
```

- Both rows are [ValueRow](condition_widgets.md)s on the same field. Their value boxes suggest the column's sample values. List operators are left out, because the column menu's checklist already covers them.
- The second row starts empty and is used only when an operator is picked. And/Or sets its `join`.
- `conditions()` returns the one or two condition rows.
- OK checks each row with `condition()` from [conditions.md](../tools/conditions.md) against the field's type. An error (such as `bad_value` for `abc` on a number column) is shown in red and the dialog stays open. Otherwise it closes with Accepted.
