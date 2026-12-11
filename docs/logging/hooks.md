# hooks.py

```python
catch_everything(logger, folder) -> TextIO
```

Installs process-wide hooks so that nothing that fails goes unlogged. No code has to be wrapped in `try`/`except` for it. Call it once, as early as possible: the designer and `workflow run` call it at start-up.

| Hook | Logs |
|---|---|
| `sys.excepthook` | `uncaught` (critical; warning for `KeyboardInterrupt`) with the traceback, then calls the previous hook, so the error is still printed. |
| `threading.excepthook` | `thread_uncaught` (critical) with the thread's name, for exceptions that end any thread, including the designer's job threads. |
| `sys.unraisablehook` | `unraisable` (error): exceptions Python cannot raise, such as in `__del__` or garbage collection. |
| `warnings.showwarning` | `python_warning` (warning) with the category, file and line. |
| the built-in `logging` root logger | `library` (warning or worse) for messages from other libraries (`LibraryHandler`). |
| `SIGTERM`, `SIGBREAK` | `signal` (warning), then the signal's default action, so the process still stops. |
| `atexit` | `stopped` when the process exits normally. |
| `faulthandler` | Hard crashes that kill Python itself (a crash inside Qt, for example). See below. |

It also logs `started` with the process id, Python version and arguments.

## Crashes

`watch_crashes` turns on `faulthandler` with a file per process, `crash-<pid>.txt` in the log folder. A clean exit closes and deletes that file. So at the next start, `report_past_sessions` treats any `crash-*.txt` it can delete as a session that died. It logs `session_died` (critical) with the fault report as `detail.fault`, or empty when the process was killed outright, and deletes the file. A file it cannot delete belongs to another session that is still running, and is left alone.

The open crash file is returned. Keep it: `faulthandler` writes to it.
