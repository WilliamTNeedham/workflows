# Data grid (`web/src/components/data-grid.tsx`)

The table for a [frame](../../webui/bridge.md#frames). Built in Workflow because UiWork's table has neither virtualisation nor custom headers.

- **Virtualised rows.** The body is as tall as all rows (`ROW_HEIGHT` 30); only the visible rows plus `OVERSCAN` (8) are rendered. `rowAt(index)` supplies a row, `undefined` while a page is loading (drawn as a skeleton), and `onRange(first, last)` reports the visible range so [`useRows`](../data/use-rows.md) can load pages of a full run.
- **Sticky header and gutter.** Each header has a type icon (a button: opens the type menu), the name (double-click renames inline), an expand icon for record, list and JSON text columns, and the menu button. Right-clicking a header (or the Menu key, or Shift+F10, on a focused one) opens its actions menu at the pointer. The gutter (`GUTTER_WIDTH` 56) numbers the rows from `frame.offset`.
- **Column widths** fit the name and the first `SAMPLE_ROWS` (60) cells, measured with canvas text metrics from the real fonts (`readFonts`, `textWidth` in [format](../format.md)), between `MIN_COLUMN` and `MAX_COLUMN`; they can be resized by dragging the header's edge (double-click fits again).
- **Cells** are formatted by [`cellText`](../format.md): nulls muted and italic, numbers right-aligned, records, lists and JSON text as muted compact JSON with a pretty-printed tooltip.
- `HeaderActions` (`onMenu`, `onActions`, `onTypes`, `onExpand`, `onRename`, `renaming`, `onRenaming`) is what the [data panel](data-panel.md) gives the grid; without it the headers are plain.
- Scrolls back to the top when the columns change.
