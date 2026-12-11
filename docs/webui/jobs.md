# Background jobs (`webui/jobs.py`)

Anything that reads data runs off the main thread. The protocol (tickets, `job_finished`) is in [bridge.md](bridge.md#jobs-anything-that-reads-data); this is the plumbing.

- **`Work`**: a function with no arguments that returns `(payload, run result or None)`. The `*_work` builders close over a freshly parsed workflow, the context and the cache that was current at the start, all immutable or private to the job, so threads share nothing and no lock exists.
- **`Job(QRunnable)`**: `Job(ticket, kind, work, log=SILENT)` runs a `Work`, turns an exception into a failure payload (`failure(None, error)`), logs it as `job_crashed` with its trace, and emits `signals.finished(Outcome)`. It is kept alive by the bridge until it reports (`setAutoDelete(False)`).
- **`Outcome(ticket, kind, payload, run)`**: `run` is set only for runs; the bridge stores it as the new result and cache.
- **`preview_work`**: `executor.preview` collecting the node's first `limit` rows; frames per port, the node's own problem and every message.
- **`schemas_work`**: `executor.input_schemas`, each schema as `[{name, dtype, kind}]`.
- **`distinct_work`**: `executor.distinct_values`, each value converted by `frames.cell`.
- **`run_work(workflow, context, scope, cache, log=SILENT)`**: passes `log` to the engine's `run` ([../engine/executor.md](../engine/executor.md#logging)). With a scope, runs `workflow.upstream(scope) | {scope}`; otherwise everything. `run_summary` reduces the `RunResult` to row and column counts per output, `reused`, `failed`, messages and the cache size. The data itself stays in Python (`result_rows` pages it).
