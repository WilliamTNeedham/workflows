# Logging (`src/workflow/logs`)

Workflow's own logging library. The engine, the command line and the desktop designer log through it. Exported Fabric notebooks use its notebook twin, which writes to a Fabric SQL database ([spark/logging.md](../spark/logging.md)).

It is the subpackage `workflow.logs`. It is not called `logging`: a folder of that name in `src/workflow` hides Python's own `logging` module whenever `src/workflow/__main__.py` is run as a file (Python puts the file's folder first on the import path), and every library that logs then fails to import. `hooks.py` uses Python's own `logging` to pick up other libraries' warnings.

| File | What it does | Docs |
|---|---|---|
| `records.py` | `Level`, `Failure` (an exception as data) and `Record` (one log entry), with a text line and a JSON-ready form. | [records.md](records.md) |
| `logger.py` | `Logger`: sends each record to its sinks and never raises. `SILENT` logs nothing. | [logger.md](logger.md) |
| `sinks.py` | Where records go: a daily file, a stream (the console), or any function. | [sinks.md](sinks.md) |
| `hooks.py` | `catch_everything`: every exception nobody caught, in any thread, plus warnings, other libraries' log messages, stop signals, exit and hard crashes. | [hooks.md](hooks.md) |

## What gets logged

| Where | Sinks | What |
|---|---|---|
| Desktop designer (`workflow`, `workflow web`) | the daily file, the designer's **Console** tab ([webui/console.md](../webui/console.md)) | Start and exit, every run (`run_started`, `planned`, `collected`, a `step_finished` per step with its rows and seconds, every engine message, `run_finished` / `run_failed`), opening, saving and exporting, every request or job that crashed with its traceback, Qt warnings, the page's console messages and JavaScript errors, a crashed page, and everything `catch_everything` catches. |
| Command line (`workflow run`) | the daily file | The same run records, plus everything `catch_everything` catches. The printed report is unchanged. |
| Exported notebook in Fabric | the Fabric SQL database, or the notebook's output when none is set | See [spark/logging.md](../spark/logging.md). |

Nothing is wrapped in `try`/`except` to be logged. Failures are caught where they already end up: the engine's own error messages, the bridge's and jobs' last-resort handlers, and the interpreter-wide hooks.

Log files are in `%LOCALAPPDATA%\Workflow\logs` on Windows (`$XDG_STATE_HOME/Workflow/logs`, else `~/.local/state/Workflow/logs`), one `YYYY-MM-DD.log` per day.
