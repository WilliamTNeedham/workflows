# Background jobs (`ui/runner.py`)

Runs and previews happen on the global thread pool, so the window stays responsive. Each job owns a deep copy of the workflow made by the main window, so a worker never touches the live document. Each job's signals object is created on the GUI thread, so its result is delivered there through Qt's event queue.

## `RunJob(workflow, context, scope, cache)`

Calls `executor.run` with the tool registry, the scope (`None` for the whole workflow) and the current [cache](../engine/cache.md). When done it emits `signals.finished(RunResult)`. An unexpected exception still produces a `RunResult` holding one `engine_error` message and the unchanged cache, so the Run button is always re-enabled. The main window keeps a reference to the job until it finishes and ignores Run while one is in progress.

## `PreviewJob(ticket, workflow, context, node_id, cache)`

Calls `executor.preview` for one node with the current cache (see [executor.md](../engine/executor.md)). When done it emits `signals.finished(ticket, Preview)`. An unexpected exception becomes a `Preview` with one error message on the node. The ticket lets the main window drop results that were overtaken by a newer selection or edit. Several previews may be in flight at once; the window keeps each job in `previews` until it reports back.
