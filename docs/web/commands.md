# Commands (`web/src/commands.ts`)

One table, `COMMANDS`, describes every user command: `new`, `open`, `save`, `saveAs`, `exportFabric`, `exit`, `undo`, `redo`, `cut`, `copy`, `paste`, `duplicate`, `delete`, `rename`, `selectAll`, `fit`, `run`, `runTo`, `clearCache`. The header menus and toolbar, the context menus and the keyboard shortcuts all read it, so a command looks and behaves the same everywhere.

A `Command` has a `label`, an `icon` (an [`IconName`](icons.md) or `null`), a `scope`, its `chords` (key combinations; the first is shown as the hint), `enabled(state)` and `run(controller)`.

| Command | Shortcut | Enabled when |
|---|---|---|
| New, Open…, Save, Save as…, Exit | Ctrl+N, Ctrl+O, Ctrl+S, Ctrl+Shift+S, Ctrl+Q | always |
| Undo, Redo | Ctrl+Z, Ctrl+Y or Ctrl+Shift+Z | there is something to undo (an edit still pending counts) or redo |
| Cut, Copy, Duplicate | Ctrl+X, Ctrl+C, Ctrl+D | a tool is selected |
| Paste | Ctrl+V | always (an empty clipboard is reported when it runs) |
| Delete | Delete or Backspace | a tool or a wire is selected |
| Rename… | F2 | exactly one tool is selected |
| Select all | Ctrl+A | the workflow has tools |
| Zoom to fit | Ctrl+0 | always |
| Run | F5 or Ctrl+R | no run in progress |
| Run to here | Shift+F5 | exactly one tool is selected and no run in progress |
| Clear cached results | | always |

`scope` is `window` for commands that work wherever the focus is, and `canvas` for the editing commands that must only act when the canvas has the focus. `commandFor(event, inCanvas, typing)` picks the command for a key event: canvas commands need the focus in the canvas and not in a text box, and Undo and Redo are left to a focused text box (which has its own history). `chordText` and `hintOf(id)` write a chord as text (`Ctrl+Z`).

The key handling itself is in [use-shortcuts.md](use-shortcuts.md).
