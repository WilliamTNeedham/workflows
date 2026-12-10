# Canvas geometry (`web/src/geometry.ts`)

Constants and pure functions for the canvas.

- `CARD_WIDTH` 184 and `CARD_HEIGHT` 52, in canvas units; `MIN_ZOOM` 0.25 and `MAX_ZOOM` 2.5; `FIT_ZOOM` 0.75 to 1; `SNAP` (8, card positions snap to it), `DUPLICATE_OFFSET` (32), `PORT_HIT` (the reach, in pixels, within which a dragged wire snaps to a port); `STEP_GAP` (the horizontal gap `insertAfter` leaves), `CLICK_SLOP` (pixels a pointer may move and still be a click), `WIRE_REACH`, `FIT_MARGIN`.
- `portOffset(count, index)` and `portPoint(node, tool, port, incoming)`: where a port sits; ports are spread evenly down the card's left (inputs) and right (outputs) edges.
- `wirePath(from, to)`: the SVG cubic curve between two points, with a minimum reach so short backwards wires still loop out.
- `clampZoom`, `zoomAt(view, anchor, k)`: a new view with the point under `anchor` unchanged.
- `fitView(nodes, size)`: a view that shows every card inside the margin with a zoom between 0.75 and 1. On each axis, a graph too big for that starts at the top or left margin instead of being shrunk further. An empty workflow centres the origin.
- `snap`, `toWorld(view, point)`, `boxOf(a, b)` and `touches(box, node)` (box selection), `revealView(view, size, node)` (scroll just enough to show a card), `centreView`.

A `View` is `{x, y, k}`: the translation of the world in pixels and its scale.
