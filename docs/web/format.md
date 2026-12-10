# Cell text (`web/src/format.ts`)

How a [frame](../webui/bridge.md#frames) cell is shown.

- `cellText(value, column)`: `null` as `null`; JSON text on one line; records and lists as compact JSON; both cut at `JSON_LIMIT` (200) with an ellipsis; numbers rounded to 9 decimals, with decimal columns always showing a point (`3.0`); everything else as text.
- `cellTip(value, column)`: for nested and JSON columns, the pretty-printed value (cut at `TIP_LIMIT`) for a tooltip; otherwise nothing.
- `PAGE_ROWS` (500), `readFonts()` and `textWidth(text, font)` (canvas measurement for the grid's column widths), `summaryText(parts)` (the non-empty parts joined for the status bar's state text) and `problemLine(problem, node)` (a problem as one line, with the node when it is another one).
- `count(n)`: thousands separators.
- `shortened`, `compactJson`, `prettyJson`.
