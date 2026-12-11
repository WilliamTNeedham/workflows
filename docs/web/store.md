# The store (`web/src/store.ts`)

The single source of UI state. `AppState` is immutable; `Store.set(change)` replaces it with a shallow merge and notifies subscribers. `getState` and `subscribe` are arrow properties, so they can be passed to `useSyncExternalStore` unbound.

| Field | Meaning |
|---|---|
| `phase`, `failure` | `connecting`, `ready` or `failed`, and the problem when failed. |
| `hello`, `registry`, `tools` | The host's greeting and the catalogue; `tools` is the index by key. |
| `theme`, `layout` | `light`/`dark`; panel sizes (`side`, `properties`, `bottom`), limited by `LAYOUT_LIMITS`, and `show`, which panels are visible. Both persisted by the host. |
| `doc` | `{workflow, saved, path, name}`. `isDirty(doc)` is `workflow !== saved`. |
| `selection`, `wire` | Selected node ids; the selected connection (a selection holds tools or a wire, not both). |
| `history`, `pending` | The undo/redo snapshots ([history.md](history.md)) and whether an edit is waiting out its 400 ms coalescing window. `canUndo(state)` and `canRedo(state)`. |
| `rename` | A counter bumped by `requestRename`; Properties focuses its Name box when it changes. |
| `view`, `fit`, `canvas` | The canvas transform, a counter that asks the canvas to fit the view, and the canvas size in pixels. |
| `data` | The preview: `node`, `status` (`idle`, `loading`, `ready`, `failed`), `frames` by port, the shown `port`, the `limit`, the node's `problem` and `full` (the frames come from a run's stored result, not a preview). |
| `run` | `running` and the last `RunResult`; cleared by any content edit. |
| `messages`, `bottomTab` | The last run's messages and which bottom tab is showing (`data`, `messages` or `console`). |
| `console`, `consoleFilter` | The log records received from the host, oldest first, at most `CONSOLE_LIMIT` (2000), and the Console's filter (`all`, `info`, `warning` or `error`; default `info`). |
| `notice` | The newest toast (`id`, `tone`, `text`). |

Helpers: `blankDocument`, `idleData`, `initialState`, `DEFAULT_LAYOUT`.
