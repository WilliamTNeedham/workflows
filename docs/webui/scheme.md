# The `workflow-app://` scheme (`webui/scheme.py`)

Chromium will not load module scripts from `file://`, so the built frontend is served from `workflow-app://app/` by a Qt URL scheme handler.

- `register()` must run **before** the `QApplication` is created. The scheme is secure, local-access, CORS-enabled and fetch-capable.
- `STATIC` is `src/workflow/webui/static`, where `npm run build` writes (committed to git, so a checkout runs with no Node.js, and packaged through `pyproject.toml`). `built()` is true when its `index.html` exists. `home()` is the start URL.
- `locate(url, root)` maps a URL to a file and returns `None` for anything missing **or outside the root** (a `..` path cannot escape).
- `content_type(path)` knows the types a Vite build emits, then falls back to `mimetypes`, then `application/octet-stream`.
- `StaticHandler` answers requests with `locate`; a miss is `UrlNotFound`.

In dev mode (`WORKFLOW_WEB_DEV` or the auto-started server) the scheme is unused and the page loads from the Vite server.
