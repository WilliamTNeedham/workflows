# Canvas (`ui/canvas.py`)

All colours come from the current [theme](theme.md). Every item reads `scene.theme` when it paints, so a theme switch is just a repaint.

## Items

- **`NodeItem`** (`QGraphicsObject`): a 184 × 52 rounded card (9 px radius) with a layered soft shadow (three translucent rounded rectangles of falling strength, `SHADOW`). It shows a 30 px category-coloured icon tile (`paint_tile`, see [theme.md](theme.md)), a bold title (the node's name, or the tool label) and a detail line under it:
  - after a run: the row count of each output, e.g. `1,616 / 384 rows` for Filter;
  - on error: "Failed" in red, with a red border and a faint red ring;
  - otherwise: the tool label when the node has a name, or the tool's category.

  The outline is `node_border`, `node_hover` under the mouse, and accent blue plus a faint accent ring when selected. When a side has more than one port, the port letters (T/F, L/R, J/L/R) are drawn inside the card next to them. The item is movable and selectable, and snaps to an 8 px grid. Moving it writes `x`/`y` back to the `Node`, redraws its wires and emits `edited(False)`.
  - **The ⋯ button.** While the card is hovered or selected (`shows_more()`), a 20 px "more" button (`assets/icons/more.svg`, `more_rect()`) shows at the right end, highlighted when the mouse is on it (`more_hovered`). Pressing it selects the card alone and emits `scene.menu_requested`, exactly like a right-click, without starting a drag. The title and detail text are elided to stop before it.
- **`PortItem`**: a small ring on the card's left edge (input) or right edge (output). It grows and fills with the accent colour on hover. Its tooltip is the port label. Pressing it starts a wire. `anchor()` is its centre in scene coordinates.
- **`WireItem`**: a 1.8 px cubic Bézier with round caps from an output to an input. It is selectable, with a 12 px hit area, and turns accent blue and thicker when selected.

## `CanvasScene(registry, theme)`

Signals:

- `node_selected(id | None)`: exactly one tool is selected, otherwise `None`.
- `edited(structural)`: any edit. `structural` is true when the data could change (nodes, wires, settings) and false for moves. The main window refreshes the preview only for structural edits.
- `notice(Message)`: status-bar notes, such as a refused loop or a bad paste.
- `menu_requested(node id | None, screen point, scene point)`: a right-click, or a press on a card's ⋯ button. On a tool that isn't selected, that tool becomes the only selection first. `None` means empty canvas.

| Method | Does |
|---|---|
| `set_theme(theme)` | repaints everything in the new theme |
| `load(workflow)` | rebuilds every item from a workflow |
| `add_node(key, point)` | adds a node centred on `point` and selects it |
| `insert_after(node_id, port, key, config, through) -> id` | adds a step right after `node_id`'s `port`. Everything wired to that port is rewired to the new step's `through` port, and those downstream nodes move one card to the right to make room. Used by the column actions of the data grid (filter, sort, select, fill, formula and the others in [main_window.md](main_window.md#column-actions)). |
| `begin_wire` / `drag_wire` / `end_wire` | draws the dashed wire being dragged. On release it looks for an opposite-direction port within reach and calls `workflow.connect(…, exclusive = not port.multiple)`. A loop is refused with a notice. Wires can be dragged from either end. |
| `delete_selected()` | removes selected wires, then selected nodes (and their wires) |
| `selected_ids()` | ids of the selected tools |
| `select_all()` | selects every tool |
| `paste(fragment, offset) -> ids` | inserts a [fragment](../engine/workflow.md#fragments) moved by `offset`, selects the new tools and emits `edited(True)`. A bad fragment gives a notice. |
| `paste_at(fragment, point) -> ids` | pastes with the fragment's top-left corner at `point` |
| `duplicate_selected()` | pastes a fragment of the selection 32 px down and right: new ids, copied settings and names, and the wires between the copies |
| `sync_wires()` | recreates all wire items from `workflow.connections` |
| `select_node(id)` | selects one node and scrolls it into view |
| `refresh_node(id)` | repaints one card (after its name or settings change) |
| `show_results(result)` | sets each card's detail line from a `RunResult` (`1,616 rows · reused` for tools taken from the cache), or clears them all for `None` |

## `CanvasView`

- Draws the theme's dot grid (hidden below 50% zoom). On an empty canvas it shows "Drag tools here from the Tools panel to start".
- The scroll bars are hidden. The wheel scrolls, and panning and fitting do the rest.
- Ctrl+wheel zooms (25%–250%) under the cursor, smoothly: each wheel notch (×1.15) sets a target that a 140 ms ease-out animation (`QVariantAnimation`) moves the scale to, and notches during an animation continue from its target. `zoom_to(value)` sets the absolute scale for each frame.
- **Left-drag on empty canvas pans** (as does middle-drag anywhere), with a closed-hand cursor. A left click on empty canvas that moves no more than 4 px clears the selection instead.
- **Ctrl+drag or Shift+drag on empty canvas draws a selection box.** The view's drag mode is switched to rubber band only for that press, and back to none on release.
- Dragging a tool still moves it, and dragging from a port still draws a wire. "Empty" means `itemAt` finds no card, port or wire under the mouse.
- Tools dropped from the palette arrive as `TOOL_MIME` data holding the tool key. Delete and Backspace delete.
- `fit()` frames every item. It never zooms past 100%, and never below 75%, so cards stay readable. When a large workflow doesn't fit at 75%, the view starts at its top-left, where the data comes in.
- Double-clicking a card does nothing special, so a double-click never interferes with dragging. Rename a tool with **F2** or **Rename…** in the card menu, which focus the Name box in the Properties panel ([main_window.md](main_window.md#panels)).
- `center_point()` is the scene point at the middle of the view, where double-clicked palette tools are placed.
