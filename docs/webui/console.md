# The console (`webui/console.py`)

Gets everything the desktop app logs to the page's Console tab, and logs what Qt and the page themselves report. The logger is in [../logging/](../logging/README.md).

## `LogRelay`

A `QObject` with one signal, `record(text)`. `send(record)` is a [sink](../logging/logger.md): it keeps the record's `data()` in `history` (the last 2000, a `deque`) and emits it as JSON. The bridge connects `record` to its `log_record` signal and serves `history` from `log_history` ([bridge.md](bridge.md#log)), so the page gets every record live, and the ones from before it loaded once it connects.

The relay is a sink like the file, so it gets every record whichever thread wrote it. Qt queues the signal to the page on the main thread.

## `catch_qt(log)`

Installs a Qt message handler: Qt's warnings, critical and fatal messages are logged as `qt_message` (warning, error, critical), with the category, file and line in `detail`. Debug and info messages are ignored.

## `LoggedPage(profile, log, parent=None)`

The `QWebEnginePage` the window uses ([window.md](window.md)).

| Page event | Logged as |
|---|---|
| `console.log` / `info` | `page_console`, debug |
| `console.warn` | `page_console`, warning |
| `console.error`, and uncaught errors in the page | `page_console`, error |
| The render process ended (crashed, killed, out of memory) | `page_crashed`, critical, with the status and exit code |

Every `page_console` record carries the source and line in `detail`.
