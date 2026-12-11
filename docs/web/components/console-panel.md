# Console panel (`web/src/components/console-panel.tsx`)

The Console tab, below the grid in the [data panel](data-panel.md): everything the app logged ([../../webui/console.md](../../webui/console.md)), oldest at the top, from `state.console`.

- **Bar**: a UiWork `ButtonGroup` with All, Info, Warnings and Errors. Each shows records at that level and above (All includes debug: the page's own console and engine-error details). The choice is `state.consoleFilter`, set with `controller.setConsoleFilter`. **Clear** empties the list (`controller.clearConsole`); the host's file keeps everything.
- **Lines**: an `ol` with, per record, the local time to the millisecond, a dot tinted by level, the event, the step (a button that selects that tool on the canvas, disabled when the tool is no longer in the document; plain text for a step of another document), the text with its rows and seconds, and, for a failure, a `<details>` whose summary is `<kind>: <text>` and whose body is the full trace.
- **Scrolling**: the list follows new records while it is scrolled to the bottom (within 24 px), and stays put when the user has scrolled up.
- Empty: "Nothing logged yet."

Styles (`.console*`) are in `web/src/data/data.css`.
