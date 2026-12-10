# Context menu rows (`web/src/menu-rows.ts`)

Builds the `MenuRow[]` for the [context menu](components/context-menu.md) from the [commands](commands.md), so it shows the same labels, icons, shortcut hints and disabled states as the Edit menu.

- `cardRows(node, state, controller)`: Run to here (for that card, not only the selection), Rename…, Cut, Copy, Duplicate, Delete. Used by the right-click menu on a card and by the card's `⋯` button.
- `wireRows`: Delete connection.
- `emptyRows(at, state, controller)`: Paste (at the click point `at`, in canvas coordinates), Select all, Zoom to fit.
