# Expand menus (`ui/expand_menu.py`)

What the expand icon in a grid header ([preview_header.md](preview_header.md)) opens, depending on the column. The [results panel](results.md#expanding-nested-columns) chooses which.

## Records: `ExpandMenu(parent, theme, field, dtype)`

A popup (a `QFrame` popup like the [column menu](column_menu.md)) titled with the column name. It holds:

- a searchable checklist ([ValueList](value_list.md)) of the record's keys, all ticked. The keys come from the struct type's fields, so no data is read;
- a **Use original column name as prefix** check box, ticked;
- **OK** and **Cancel**.

The popup is 280 px wide and as tall as its keys need (250 px plus 26 px per key, at most 380 px), so a record with three keys doesn't open a mostly empty box. OK emits `chosen(ExpandRequest(field, keys, prefix))` and closes. `keys` is empty when every key is ticked, meaning all keys, and otherwise the ticked keys in order. With nothing ticked, OK just closes. `show_at(point, above)` places it with [place_popup](popup.md) and focuses the search box. `record_keys(dtype)` gives the key names of a struct type (none for anything else).

## Lists: `list_menu(parent, field, choose)`

A `QMenu` (deleted when closed) with plain text entries and no icons:

| Entry | Sends |
|---|---|
| Expand to new rows | `ExplodeRequest(field)` |
| Extract values… | asks a separator (default `, `), then `FormulaRequest(field, "ListJoin([field], 'sep')")` |
| Count items | `FormulaRequest(field, "ListLength([field])")` |

The last two are the List [transforms](transforms.md). `choose` receives each request.

## JSON text columns

Text columns whose values are JSON need no menu: the expand icon sends `ParseJsonRequest(field)` straight away.
