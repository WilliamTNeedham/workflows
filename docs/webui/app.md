# Starting the web designer (`webui/app.py`)

`launch(path=None, use_server=True)` is what `runtime`, `python -m runtime` and `runtime web` call ([../cli.md](../cli.md)). It returns the exit code.

## Which frontend is loaded

In order:

1. **`RUNTIME_WEB_DEV` is set**: that URL (for example `http://localhost:5173`, a dev server you started yourself). Nothing is started.
2. **`use_server` and Node.js is available**: if `web/node_modules` is missing, `npm install` runs first (output shown). Then a Vite dev server is started as a child process on a free port ([devserver.md](devserver.md)); once it answers, the window loads it, so edits to `web/src` reload live. The server is stopped when the window closes, on normal exit (`atexit`) and in the `finally` of `launch`.
3. **The built files** in `src/runtime/webui/static` (from `npm run build`), when step 2 is skipped (`--static`, no Node.js, `npm install` failed) or fails.
4. **Nothing built**: the window shows `missing.html`, and the terminal gets one line: run `npm run build` in `web/` (or install Node.js to use the dev server).

When a dev server is in use, `QTWEBENGINE_REMOTE_DEBUGGING=9222` is set unless already defined, so the page can be inspected at `http://localhost:9222`.

## Then

`scheme.register()` runs before the application exists. `AA_ShareOpenGLContexts` is set, the `QApplication` is created, the window icon (`assets/icons/app.svg`) is set, the `WebWindow` is created with the resolved workflow path (the page opens it after `hello`) and shown, and the event loop runs.
