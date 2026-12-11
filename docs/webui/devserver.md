# The dev server (`webui/devserver.py`)

Starts and stops the Vite dev server (`npm run dev`) as a child process, so `workflow` can show live-reloading frontend work with no second terminal. Used by [app.md](app.md).

| Name | What it does |
|---|---|
| `WEB_DIR` | The repository's `web/` folder. |
| `npm_path()` | `shutil.which("npm")`: finds `npm.cmd` on Windows. |
| `available()` | `web/package.json` exists and `npm` is found. |
| `ensure_dependencies()` | True when `web/node_modules` exists; otherwise runs `npm install` there, printing what it does, and reports whether it worked. |
| `free_port()` | A free local port, found by binding port 0. |
| `responds(url)` | Whether the URL answers an HTTP request. |
| `DevServer.start()` | Runs `npm run dev -- --port <free> --strictPort` in `web/`, then polls the URL every 0.25 s for up to 40 s. Returns true when it answered; false (after stopping the process) if the process exits early or the time runs out. `url` holds `http://localhost:<port>`. |
| `DevServer.stop()` | Windows: `taskkill /T /F` on the process tree (npm starts node as a child, so terminating npm alone would leave Vite running). Elsewhere: SIGTERM to the process group (it is started in its own session). Kills after 5 s. Safe to call twice. |

The child gets `VITE_CONFIG_NATIVE_IGNORE_WARNING=true` in its environment, which silences a Vite notice about the extensionless imports in the linked UiWork theme plugin. Its output is discarded except errors.
