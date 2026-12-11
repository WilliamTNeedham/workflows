# The web designer host (`src/workflow/webui`)

The Python half of the web designer. It opens a PySide6 window that contains one `QWebEngineView`, loads the React app from `web/` into it, and answers the app's requests over a `QWebChannel`. It sits beside the Qt designer (`src/workflow/ui`) and shares nothing with it: both sit on the same engine, formula and tools packages, which are unchanged.

The frontend is documented in [../web/](../web/README.md). **The contract between the two is [bridge.md](bridge.md)**; read it first.

## Who owns what

- **The frontend owns the document** (the workflow JSON, dirty flag, selection, canvas view, undo history). Every request that needs the workflow carries it.
- **Python owns files, dialogs, settings, the result cache and running jobs.** The cache is an immutable value replaced after each run; jobs run on deep copies, so nothing is locked.
- The engine is the source of truth for tools, settings, messages and formulas. The registry is fetched from it, never copied.

## Files

| File | What it does | Docs |
|---|---|---|
| `protocol.py` | The JSON envelope: decoding requests, encoding replies, problems, host message templates. | [protocol.md](protocol.md) |
| `bridge.py` | The `QObject` registered on the channel: every slot. | [bridge.md](bridge.md) |
| `registry_json.py` | The tool catalogue, data types, formula functions and icons as JSON. | [registry_json.md](registry_json.md) |
| `frames.py` | Polars frames and schemas as JSON pages, type kinds. | [frames.md](frames.md) |
| `jobs.py` | Background jobs for previews, schemas, distinct values and runs. | [jobs.md](jobs.md) |
| `console.py` | The log relay to the page, Qt's own messages and the page's console and crashes in the log. | [console.md](console.md) |
| `dialogs.py` | Native dialogs behind an interface, so tests can script them. | [dialogs.md](dialogs.md) |
| `preferences.py` | Theme, layout and last folder in `QSettings`. | [preferences.md](preferences.md) |
| `scheme.py` | The `workflow-app://` scheme that serves the built files. | [scheme.md](scheme.md) |
| `window.py` | The main window: web view, channel, title, close protocol. | [window.md](window.md) |
| `app.py` | `launch()`: dev server, scheme, application, window. | [app.md](app.md) |
| `devserver.py` | Starts and stops the Vite dev server as a child process. | [devserver.md](devserver.md) |
| `missing.html` | The page shown when nothing is built (an asset, not code). | [app.md](app.md) |

## Running it

| Command | Result |
|---|---|
| `workflow` or `python -m workflow` | Opens the web designer from the built UI in `static/`. No Node.js needed (see [app.md](app.md)). |
| `workflow web [file.flow]` | The same, opening a workflow. |
| `workflow web --dev` | Starts the Vite dev server instead, for frontend work (needs Node.js). |
| `workflow design [file.flow]` | The Qt designer, unchanged. |

For the frontend developer: `npm run dev` in `web/` and `WORKFLOW_WEB_DEV=http://localhost:5173 workflow web`, or just `workflow web --dev`. Run `npm run build` and commit `src/workflow/webui/static` before shipping.

## Tests

`tests/test_webui.py` ([../tests.md](../tests.md)) calls the bridge slots directly, with scripted dialogs and a temporary settings file; it never needs a browser or Node.
