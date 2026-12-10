# Undo history (`web/src/history.ts`)

Pure functions over an immutable `History` value `{undo, redo, current}`: arrays of whole workflow snapshots and the last recorded one. The value lives in the [store](store.md) (`state.history`); the [controller](controller.md) owns the timer.

- `startHistory(workflow)`: an empty history whose `current` is the workflow (used when a document loads).
- `record(history, workflow)`: does nothing when the workflow equals `current` (same object, or equal JSON), otherwise pushes `current` on `undo`, makes the workflow `current` and clears `redo`. `undo` is limited to `HISTORY_LIMIT` (200) entries, oldest dropped first.
- `stepBack(history)` and `stepForward(history)`: the history after one undo or redo, or `null` when there is nothing to do.
- `sameWorkflow(a, b)`: reference equality, then JSON equality.
- `HISTORY_DELAY` (400 ms): how long edits are coalesced.

**Coalescing.** `controller.commit` swaps the workflow in at once and marks `state.pending`; 400 ms after the last edit (or immediately before an undo, redo or save) `flushHistory` records one step. Typing in a text box, dragging a slider or a burst of moves is therefore one undo. While an edit is pending, Undo is enabled (`canUndo` looks at `pending` too).

**Dirty.** The document is dirty when `doc.workflow !== doc.saved` (by reference). When a flush finds the workflow structurally equal to the saved one it swaps in the saved object, so undoing back to the saved state (or moving a card there and back) clears the dirty mark. Snapshots keep object identity, so undoing to the saved snapshot restores the saved reference itself.
