# logger.py

```python
Sink = Callable[[Record], None]
Logger(sinks=(), run="", workflow="")
SILENT = Logger()
```

`Logger` is a small frozen value: the sinks, plus the run id and workflow name it stamps on every record. Pass it to whatever should log. It is never global: the engine's `run(..., log=)`, the bridge, the jobs and the window each get the one they should use.

| Member | Does |
|---|---|
| `bind(run="", workflow="")` | A logger with the same sinks that stamps this run and workflow on every record. The bridge binds one per run. |
| `emit(record)` | Sends the record to every sink. A sink that raises does not stop the others, and the logger never raises: each failure is sent to the other sinks as a `sink_failed` record with its traceback, and printed to the real stderr if they fail too. |
| `log(level, event, text="", **fields)` | Builds a `Record` and emits it. |
| `debug` / `info` / `warning` / `error(text, **detail)` | Free-text messages (event `message`) with the keywords as `detail`. |
| `exception(error, event="exception", level=ERROR, **fields)` | A record carrying `Failure.of(error)`. |

`SILENT` has no sinks: `emit` returns at once, so code that takes a logger costs nothing when none is given (previews, tests).
