# Executor (`engine/executor.py`)

## `plan(workflow, registry, context, scope=None, cache=EMPTY) -> Plan`

Walks the nodes in topological order and calls each tool's `build`. The result is a set of **lazy** Polars frames per node output. For each node:

1. An unknown tool key is reported as `unknown_tool` (error).
2. If any upstream node failed, the node is skipped with a `skipped` warning, so one mistake doesn't flood the message list.
3. Frames wired into each input port are gathered in wiring order. A required port with nothing wired in is reported as `input_not_connected`.
4. If the [cache](cache.md) holds frames for the node's key, they are used as its outputs (`frame.lazy()`) and the node is added to `reused`. Otherwise `build` is called with `tool.configure(node.config)`. Every output's schema is then resolved with `collect_schema()`. Missing fields, type errors and formula errors therefore surface here, against the right node, before any data is read.
5. For sink tools, the frame wired into `sink_port` is remembered.

`scope` is a set of node ids. When given, only those nodes are planned (still in dependency order), and everything else is left out. `input_schemas` passes a node's ancestors, and `preview` and `distinct_values` pass the ancestors plus the node itself, so a change elsewhere in the workflow costs nothing.

`Plan` holds `order`, `frames`, `sinks`, the resolved `configs`, the `failed` ids, the `messages`, every node's cache `keys` (for the whole workflow, whatever the scope), the `reused` ids, each planned node's build time in `seconds` and the exception behind each failed node in `errors` (for logging its trace).

## `run(workflow, registry, context, scope=None, cache=EMPTY, log=SILENT) -> RunResult`

1. Plans the workflow, or only the nodes in `scope`. The designer's **Run to here** passes a node and its ancestors. Write File tools outside the scope don't write.
2. Collects **every** output of every planned node, plus each sink's input, in one `pl.collect_all` call. Polars eliminates common subplans, so a source read by ten downstream tools is still read once.
3. If that combined collection fails (an error that only appears on real data, such as a bad cast), it falls back to `collect_each`. That collects node by node in order, pins the error on the first node that fails, and marks everything downstream of it as `skipped`.
4. Calls `sink` for every sink tool whose input was collected, adding a `written` message.
5. Builds the new cache: `cache.updated(live keys, outputs of every node that ran without error)`.
6. Appends `run_complete` with the node count and elapsed seconds, or `run_complete_reused` with the number of reused tools as well.

`RunResult` holds `frames[node_id][port] -> DataFrame` (sinks are keyed by their `sink_port`), `messages`, `seconds`, the `reused` node ids and the new `cache`. Pass that cache to the next run. `ok` is true when there are no errors, and `failed_nodes()` lists the nodes that have an error.

### Logging

`log` is a [`Logger`](../logging/logger.md), already bound to a run id and the workflow's name by the caller. `SILENT` logs nothing. A run logs:

| Event | When |
|---|---|
| `run_started` | First, with the node count and the scope. |
| `planned` | After planning, with the total build time, the step count and the reused count. |
| `step_failed` | Each node that failed to plan or collect, with its exception and trace. |
| `collected` | After the combined collection, with its time and frame count. |
| `combined_collect_failed` | A warning when the combined collection failed and `collect_each` takes over. |
| `write_failed` | A sink that raised, with its trace. |
| `step_finished` | Each node that produced data: `rows` is its first port's height; `seconds` its build plus write time; `detail` has every port's rows, `reused`, `planned_seconds` and `write_seconds`. |
| every engine message | At its level, with its code as the event and its node, step and tool. |
| `run_finished` / `run_failed` | Last, with the elapsed seconds and the message counts. |

Polars runs every step in one `collect_all`, so a step's own share of the collection cannot be measured; per-step time is its build and write time, and the collection's time is in `collected`. `collect` and `collect_each` take the same `log`.

Results hold full DataFrames so any tool's output can be browsed after a run. Very large workflows will hold everything in memory. Before a run, the designer browses previews (below) instead, which read only the first rows.

## `input_schemas(workflow, registry, context, node_id, cache=EMPTY)`

Returns `{input port: [schema per wire]}` for a node, by planning only its ancestors. No data is read beyond what schema inference needs.

## `preview(workflow, registry, context, node_id, limit=500, cache=EMPTY) -> Preview`

The live preview the designer shows when a tool is selected, without pressing Run.

1. Plans the node and its ancestors only (`scope`).
2. If the node failed to plan, returns no frames, with the plan's messages.
3. Otherwise collects `head(limit)` of every output, plus the sink input for an Output tool, in one `pl.collect_all`. Polars pushes the limit down where it can, so most previews read only the start of each file.
4. An error that appears only while collecting is added as a message on the node.

`Preview` holds `node`, `frames` (`{port: DataFrame}`), `messages` and `limit`. `error()` returns the message to show above the grid: the node's own error first, otherwise the first warning or error from upstream. An upstream problem is usually the root cause of a `skipped` node, so it is more useful than the `skipped` notice itself.

`PREVIEW_ROWS` (500) is the default limit.

## `distinct_values(workflow, registry, context, node_id, port, column, limit=1000, cache=EMPTY) -> (values, truncated)`

Like `preview` and `input_schemas`, it plans with the given cache, so after a run it reads from memory instead of the source files.

The sorted distinct values of one column of one output, nulls first. Used by the value checklists in the designer's column menu and conditions editor. It plans the node and its ancestors, then collects `unique().sort().head(limit + 1)` of the column. `truncated` is true when there were more than `limit` values, and the UI then shows "List may be incomplete." An output that doesn't plan gives `([], False)`.

`DISTINCT_LIMIT` (1000) is the default limit.

## `failure(node_id, error) -> Message`

Turns an `EngineError` into its message. Any other exception becomes `engine_error` with the exception's type name and text.
