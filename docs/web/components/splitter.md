# Splitter (`web/src/components/splitter.tsx`)

A divider between two panels (`axis` `x` for a vertical bar, `y` for a horizontal one). Dragging calls `onResize(delta)` with the pointer's movement in pixels; the arrow keys of its axis call it with 16. It is a focusable `separator` with an `aria-label`. A thin accent grip shows on hover, focus and while dragging. The owner decides what a delta means and clamps it (`controller.setLayout`), and the host remembers the sizes.
