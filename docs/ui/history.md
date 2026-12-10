# Undo history (`ui/history.py`)

Undo and redo work on whole-workflow snapshots. A snapshot is the workflow as compact JSON text, so it can't be changed by later edits and comparing two snapshots is a string compare. Workflows are small (a few kB), so 200 snapshots cost little memory.

- `snapshot(workflow, registry) -> str`: the workflow's `to_dict()`, with each node's config passed through `tool.configure`. Then a config with a missing default and the same config with the default filled in give the same snapshot. The Properties panel fills defaults when a tool is first shown, and that must not count as an edit.
- `restore(state) -> Workflow`: a fresh workflow from a snapshot.

## `History(limit=200)`

| Member | Does |
|---|---|
| `current` | The snapshot of the workflow as last recorded. |
| `reset(state)` | Starts over at `state` with nothing to undo or redo (new or opened file). |
| `record(state) -> bool` | If `state` differs from `current`, pushes `current` onto the undo list, makes `state` current and clears redo. Returns whether anything was recorded. The oldest snapshot is dropped past the limit. |
| `undo() -> state or None` | Moves back one snapshot and returns it. `None` when there is nothing to undo. |
| `redo() -> state or None` | Moves forward one snapshot. |
| `can_undo()`, `can_redo()` | For enabling the actions. |

How the [main window](main_window.md#undo-and-redo) records edits and applies snapshots is described there.
