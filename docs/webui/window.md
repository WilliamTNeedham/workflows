# The window (`webui/window.py`)

`WebWindow(startup, settings, dialogs, dev_url, log=SILENT, relay=None)` is a `QMainWindow` whose only content is a `QWebEngineView`. Its page is a [`LoggedPage`](console.md), so the page's console messages and a crashed render process are logged; `log` and `relay` are passed on to the bridge.

- **Bridge**: builds the [`Bridge`](bridge.md) with `NativeDialogs` (or the given ones) and hooks `on_document` to the title and `on_close` to a real close.
- **Channel**: `install_channel()` registers the bridge as `workflow` on a `QWebChannel`, and injects Qt's `qwebchannel.js` (read from Qt resources) into the page at document creation, in the main world, so the page needs no copy of it and no network.
- **Loading** (`load()`): the dev URL (`dev_url`, else the `WORKFLOW_WEB_DEV` variable) if there is one; else the built files through [`scheme`](scheme.md); else `missing.html` with the folder filled in.
- **Look**: the page background is set from the saved theme before the page loads, so there is no white flash in dark mode.
- **Title**: `● name — Workflow`, the dot only while the document is dirty.
- **Close protocol**: with a dirty document `closeEvent` ignores the close and emits `bridge.close_requested`; the page confirms, then calls `close_window`, which sets `closing` and closes. Geometry is saved on a real close and restored at start (default 1500 x 920).
