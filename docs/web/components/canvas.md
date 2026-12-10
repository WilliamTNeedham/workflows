# Canvas (`web/src/components/canvas.tsx`)

The graph: HTML cards ([node-card](node-card.md)) and the SVG [wires](wires.md) inside one "world" element moved and scaled by a CSS transform from `state.view`. The frame (`data-canvas`, focusable) receives every pointer event and decides what it hit from the target's `data-*` attributes (`data-more`, `data-port`, `data-handle`, `data-wire`, `data-node`). Its look is in `canvas.css` ([styles](../styles.md)).

## Gestures

| Gesture | Behaviour |
|---|---|
| Press a card | Selects it (Ctrl or Shift toggles it in or out of the selection). Dragging moves every selected card together; the grabbed card snaps to the 8 px grid (`SNAP`) and the others keep their distance to it. Pressing a card that is part of a multi-selection and releasing without moving selects just that card. |
| Drag from a port | A dashed live wire follows the pointer. Ports that can take the wire glow; the nearest one within `PORT_HIT` of the pointer (or the nearest on the card the pointer is over) is the target and the wire snaps to it. Cards that would make a loop get no glowing ports. Works from an output to an input and from an input back to an output. Releasing on a target calls `controller.connectPorts`: an input that accepts one wire replaces its old wire (engine `connect(exclusive)`); a loop is refused with a notice. Releasing elsewhere does nothing; Escape cancels. |
| Click a wire | Selects it (accent colour with end handles). Delete removes it. |
| Drag a handle of the selected wire | Reconnects that end: the old wire is hidden while the new one is dragged and replaced when it lands on a valid port; dropping on nothing keeps the old wire. |
| Drag empty canvas | Pans (middle button too); a click without moving clears the selection. |
| Ctrl or Shift + drag empty canvas | Box select: cards touching the box are added to the selection live and committed on release. |
| Wheel | Plain wheel pans (Shift for sideways); Ctrl+wheel (and a trackpad pinch) zooms smoothly at the pointer: each event moves a target zoom and an animation frame eases towards it. Zoom is 0.25 to 2.5. |
| Right-click, or the `⋯` button on a hovered or selected card | The [context menu](context-menu.md): on a card [`cardRows`](../menu-rows.md), on a wire Delete connection, on the background Paste (at the click), Select all and Zoom to fit. Right-clicking an unselected card selects it first. |
| Drop from the palette | `controller.addTool` at the drop point, centred and snapped. The palette sets the drag type `TOOL_MIME`. |

**Dragging does not touch the store.** While cards drag, only local offsets change; on release the offset is committed once (`moveSelected`), which is one undo step and does not clear the run result. Wire previews and box selection are also local; only their result is committed. The latest values are mirrored in a ref so a quick release never reads stale state.

## View

The background is plain. A `fit` request (a document loaded, Zoom to fit) glides the view to `fitView` over 220 ms; a graph too big for 75 % zoom starts at the top left. The pointer position in canvas coordinates is reported to the controller (`setPointer`) so Paste lands under the mouse. An empty workflow shows a hint.

Each card shows the last run's row counts (`1,234 rows`, one number per output port, `· reused` when the tool came from the cache), `Failed` for a failed tool, and otherwise the category (or the tool's name when the card carries a note).
