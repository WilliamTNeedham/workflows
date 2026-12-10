# Result cache (`engine/cache.py`)

Lets a run reuse the output of every tool that hasn't changed since the last run, instead of reading and computing it again. Previews, field lists and value lists use the same cache, so after one run they no longer re-read the source files.

## Node keys

`node_keys(workflow, registry, context) -> {node id: key}` gives each node a key (a 32-character BLAKE2b hex digest) of everything that decides its output:

- the tool key;
- its resolved configuration (`tool.configure(node.config)`, so a missing default and an explicit default give the same key);
- the tool's `fingerprint(config, context)`: outside state the output depends on. [Read File](../tools/input_data.md) returns the file's absolute path, modification time and size, so editing or replacing the file changes the key. Most tools return `None`;
- the key and port of every wire coming in, in wiring order.

Because a key includes the keys upstream of it, changing one tool changes the key of everything downstream and nothing upstream. Moving a tool on the canvas, renaming it, or editing an unrelated branch changes no keys. Nodes with an unknown tool, or with a failed `fingerprint`, get no key, and neither does anything downstream of them. A workflow with a loop gets no keys.

Keys are cheap to compute (no data is read), and `executor.plan` computes them on every plan.

## `Cache`

A frozen value: `entries` maps a node key to that node's output frames (`{port: DataFrame}`). It is never changed after it is made, so the designer can hand the same cache to a run and several previews on other threads at once without locks. A run returns a **new** cache.

| Member | Does |
|---|---|
| `get(key)` | The frames for a key, or `None` (also for a `None` key). |
| `len(cache)` | Number of entries. |
| `updated(live, fresh) -> Cache` | A new cache holding `fresh`, plus the old entries whose keys are still in `live` (the keys of the current workflow). Entries for tools that were since changed or deleted are dropped, so the cache never grows past one entry per tool. |

`EMPTY` is the empty cache, and the default everywhere a cache is accepted.

## What gets cached

Only tool **outputs** of nodes that ran without error. Write File has no outputs, so it is never reused: every run writes its file. Reused frames are the same DataFrames as last time, held once in memory and shared with the run's results.

Tools whose output changes without their inputs or settings changing are reused anyway. That covers formulas using `Now()` or `Today()`, Filter's "is in the last N days", and files read by anything other than Read File. Use **Workflow → Clear cached results** in the designer to force a full recompute.
