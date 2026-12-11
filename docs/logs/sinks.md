# sinks.py

A sink is any function that takes a `Record`. These are the built-in ones.

| Function | Returns |
|---|---|
| `log_folder()` | Where log files go: `%LOCALAPPDATA%\Workflow\logs`, else `$XDG_STATE_HOME/Workflow/logs`, else `~/.local/state/Workflow/logs`. |
| `file_sink(folder)` | A sink that appends `record.line()` to `<folder>/<local date>.log`, creating the folder when needed. The file is opened, written and closed for each record, so every record is on disk at once (nothing is lost if the process dies next), and records from several threads are written whole with no shared state. |
| `stream_sink(stream=None, least=INFO)` | A sink that writes `record.line()` to a stream and flushes. Records below `least` are skipped. Without a stream, warnings and worse go to stderr and the rest to stdout. |

The designer's console sink is `LogRelay.send` ([webui/console.md](../webui/console.md)).
