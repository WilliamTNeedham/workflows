# records.py

## Level

`debug`, `info`, `warning`, `error`, `critical` (a `StrEnum`).

## Failure

An exception kept as data: `kind` (the exception class name), `text` (`str(error)`) and `trace` (the formatted traceback, one line per item). `Failure.of(error)` builds it. `data()` is its JSON form.

## Record

One log entry. Every field but `level` and `event` is optional.

| Field | Is |
|---|---|
| `level`, `event` | How serious, and what happened as a short code (`run_started`, `step_finished`, `uncaught`, an engine message code such as `file_not_found`, or `message` for free text). |
| `text` | A sentence for people. |
| `run`, `workflow` | The run's id and the workflow's name. A bound logger fills them in ([logger.md](logger.md)). |
| `node`, `step`, `tool` | The step: its node id, its title (note or tool label) and its tool label. |
| `rows`, `seconds` | The step's main output row count, and how long it took. |
| `detail` | Anything else, as data (ports and their rows, a path, a signal number). |
| `failure` | The exception, when there was one. |
| `at` | When, in UTC. |

`line()` is the record as one line of text, with the time shown in local time, followed by the traceback lines indented when there is a failure:

```
2026-12-10 19:36:16.887  INFO      step_finished  run 485fa924  [n7 By region]  5 rows  0.000s  {"ports": {"out": 5}, ...}
```

`data()` is the JSON-ready dictionary the designer's console receives.
