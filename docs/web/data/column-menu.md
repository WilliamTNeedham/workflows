# Column menus (`web/src/data/column-menu.tsx`)

The menus of the data grid's column headers, laid out like Power Query's: the ▾ button only sorts and filters, and right-clicking a header gives the column actions. Each one calls `actions.request(ColumnRequest)` ([column actions](../column-actions.md)); the controller applies it.

- `ColumnMenu`: the ▾ menu, the same as Power Query's filter drop-down. Sort Ascending, Sort Descending, Remove Empty, the typed filter submenu (Text, Number or Date Filters, each operator opening the [Filter rows dialog](dialogs.md)), then a searchable [value checklist](../editors/value-list.md) with Select all, OK and Cancel. OK uses `not one of` when the unchecked set is shorter.
- `ActionsMenu`: the header's right-click menu (also the Menu key or Shift+F10 on a focused header), in Power Query's order: Remove, Remove Other Columns, Duplicate Column; Remove Duplicates, Keep Duplicates; Change Type (common types, then More types, with friendly labels and icons), Transform by type group ([transforms](../transforms.md); some ask an [argument](dialogs.md)); Replace Values and Split Column ▸ By Delimiter (text-like columns only), Group By, Fill ▸ Down/Up; Unpivot Other Columns; Rename (`actions.rename`, an inline edit in the header).
- `TypeMenu`: the type-icon menu (types only).
- `ExpandMenu`: for a record column a checklist of its keys (from the frame's `keys`) with the prefix option; for JSON text, a parse step.
- `ListMenu`: Expand to new rows, Extract values and Count items.
- `useDistinct(target)`: the distinct values of the column through `start_distinct_values`, with `truncated` and `loading`.
- `MenuTarget` is `{node, port, column, spot}`; `MenuActions` is `{request, rename, close}`.
