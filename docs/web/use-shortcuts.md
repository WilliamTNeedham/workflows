# Keyboard shortcuts (`web/src/use-shortcuts.ts`)

`useShortcuts()` installs one `keydown` listener on the window (called once, from the app's shell). For each key event it finds the target's context: *typing* when the target is inside an `input`, `textarea`, `select` or content-editable element, and *in canvas* when it is inside an element marked `data-canvas` (the [canvas](components/canvas.md)). [`commandFor`](commands.md) maps the key to a command; if the command is enabled it runs, and the browser's own action (F5 reload, Ctrl+R, Ctrl+S, Ctrl+D…) is always prevented for a matched key.

So F5, Ctrl+R, Shift+F5 and the file shortcuts work everywhere; the editing shortcuts (Ctrl+X/C/V/D/A, Delete, Backspace, F2, Ctrl+0) only when the canvas has the focus; and Ctrl+Z, Ctrl+Y in a text box stay with the text box. The canvas takes the focus when it is clicked or when a tool is dropped on it, and gets it back when a context menu closes.
