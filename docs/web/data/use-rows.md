# Rows hook (`web/src/data/use-rows.ts`)

`useRows(node, port, frame, full)` gives the grid its rows: `rowAt(index)` and `onRange(first, last)`.

- For a preview, or inside the first page of a full run, `rowAt` reads `frame.rows`.
- For a full run (`full`), `frame.height` is the whole row count and `frame.rows` is page 0. `onRange` is called with the visible rows; each page of `PAGE_ROWS` (500) not yet held is asked once through `result_rows` and kept in a map keyed by page. A change of frame drops the pages and the asked set. A row not loaded yet is `undefined`, which the grid draws as an empty row.
