# Column menu (`ui/column_menu.py`)

`ColumnMenu(parent, theme, field, dtype, values, truncated)` is the popup that opens from a column's ▾ in the data grid ([preview_header.md](preview_header.md)), modelled on Power Query's column menu.

```
↑ Sort ascending
↓ Sort descending
───────────────
  Rename…
  Change type      ▸
  Transform        ▸   (by type)
  Duplicate column
───────────────
  Remove column
  Remove other columns
  Fill             ▸   (Down / Up)
───────────────
  Number filters   ▸   (Text / Number / Date filters, by type; Remove empty first)
  Replace values…        (every type except records, lists and binary)
  Split by delimiter     (same)
  More             ▸   (Remove duplicates, Keep duplicates, Group by, Unpivot other columns)
───────────────
[ Search          ]
☑ (Select all)
☑ 4
☑ 7
…
            [ OK ] [ Cancel ]
```

The actions sit in a scroll area above the checklist. On a normal screen the menu is about 590 px tall and nothing scrolls. On a short screen the menu shrinks: the checklist can go down to 96 px and the actions area to 96 px (it then shows a scroll bar), so the menu's minimum height is about 290 px and [place_popup](popup.md) can always fit it on screen. Rarely used actions are grouped in submenus so the list stays short.

It doesn't change the workflow itself. Every choice closes the menu and emits `chosen(request)`. The [main window](main_window.md#column-actions) turns the request into a step. Buttons that open a submenu are marked with the `submenu` property so the stylesheet lines their icons up with the plain buttons.

| Choice | Request |
|---|---|
| Sort ascending / descending | `SortRequest(field, descending)` |
| Rename… | Closes the menu and emits `rename_started()`. The Data panel then opens the header's inline name box on that column, and its result is a `RenameRequest`. |
| Change type ▸ | `TypeRequest(field, type_name)`, from the [type menu](#type-menu) below. |
| Transform ▸ | `FormulaRequest(field, expression)`, from the [transforms](transforms.md) of the column's family. Rounding asks for the decimal places first. Text columns also list **Parse JSON**, which sends `ParseJsonRequest(field)`. Every formula is written with `field_reference` and `text_literal`, so column names holding `]` or `'` work. Types with no entry (binary and other rare types) have no Transform button. |
| Duplicate column | `FormulaRequest(field, "[field]", output="<field> - Copy")` (with `]` doubled in the name) |
| Remove column | `RemoveRequest(field, others=False)` |
| Remove other columns | `RemoveRequest(field, others=True)`: keep only this column |
| Fill ▸ Down / Up | `FillRequest(field, up)` |
| Number filters ▸ Remove empty | `FilterRequest` with `is not empty` for text, `is not null` otherwise |
| A filter in the typed submenu | Opens the [Filter rows dialog](filter_dialog.md). OK gives a `FilterRequest` with its one or two conditions. |
| More ▸ Remove duplicates / Keep duplicates | `DuplicatesRequest(field, keep)` |
| Replace values… | `ReplaceRequest(field)` |
| Split by delimiter | `SplitRequest(field)` |
| More ▸ Group by | `GroupRequest(field)` |
| More ▸ Unpivot other columns | `UnpivotRequest(field)` |
| OK on the checklist | A `FilterRequest` with one list condition. If every value is still ticked it does nothing. |

Replace values and Split are offered for every column type except records, lists and binary (`accepts_text_tools`): the Replace Values and Split Column tools turn other types into text. Submenus list their entries without icons, except More, where every entry has one, so the icon column is never half empty.

## Requests

All are frozen dataclasses with a `field`.

- **`SortRequest(field, descending)`**.
- **`RenameRequest(field, name)`**, **`TypeRequest(field, type_name)`**, **`RemoveRequest(field, others)`** and **`FillRequest(field, up)`**.
- **`FilterRequest(conditions)`**: a tuple of [condition rows](../tools/conditions.md). `has_or()` is true when any row after the first joins with Or. Such a request can't be appended to an existing And-list without changing its meaning.
- **`FormulaRequest(field, expression, type_name="", output="")`**: set `output` (or, when empty, `field`) to the formula's `expression`, cast to `type_name` when it is not empty. With an `output` other than `field` it adds a new column.
- **`DuplicatesRequest(field, keep)`**: `keep=False` keeps the first row of each value (the Unique output), `keep=True` keeps the repeats (the Duplicates output).
- **`ReplaceRequest(field)`**, **`SplitRequest(field)`**, **`GroupRequest(field)`**, **`UnpivotRequest(field)`**.
- **`ExpandRequest(field, keys, prefix)`**, **`ExplodeRequest(field)`** and **`ParseJsonRequest(field)`** come from the grid's expand icon ([expand_menu.md](expand_menu.md)) and from Transform ▸ Parse JSON. `keys` is the tuple of record keys to expand, empty meaning all of them.

## Type menu

`type_name(dtype)` gives the [TYPES](../engine/datatypes.md) name of a Polars type, or `""` when it has none (such as a list or a record).

`type_menu(parent, theme, dtype, choose)` builds a `QMenu` in Power Query's style. It lists the common types (`COMMON_TYPES`) with their type icons and friendly labels from `TYPE_LABELS` (*Decimal number*, *Whole number*, *Text*, *True/False*, *Date/Time*, and so on), then a separator and a **More types** submenu with the rest (`MORE_TYPES`). The column's current type is bold and disabled. A choice calls `choose(name)` with the type's key (`Float64`, not *Decimal number*). `add_types` fills one menu this way. The column menu's Change type submenu and the header's type-icon menu both use `type_menu`.

## `list_condition(field, checked, unchecked)`

Builds the checklist's condition using the shorter list. Unticking 2 of 50 values gives `is not one of [those 2]` rather than `is one of [48 values]`, which also keeps rows with values that weren't in the list when it was read. This is what Power Query does.

## Showing

`show_at(point, above=0)` places the popup with [place_popup](popup.md) (below the header, or above it when the screen has no room below, shrinking if needed), shows it and focuses the search box. The Data panel passes the header's height as `above`. `values` and `truncated` come from `distinct_values` (see [executor.md](../engine/executor.md)) through the results panel.

The constructor sizes the menu to its natural height with `fit_actions()`: the actions' height plus the checklist (150 px, see [value_list.md](value_list.md)), the buttons and the frame. The scroll area (`actions_area`) has the object name `actionsScroll` so the stylesheet makes it transparent.
