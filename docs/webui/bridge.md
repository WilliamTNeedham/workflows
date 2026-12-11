# The bridge contract (`webui/bridge.py`)

This page is the contract between the Python host and the web designer. Everything the web UI can ask of Python is here, with the exact JSON that goes each way. The Python side is `Bridge` in `src/workflow/webui/bridge.py`; the TypeScript side is [`web/src/bridge.ts`](../web/bridge.md) with the types in [`web/src/protocol.ts`](../web/protocol.md). When the contract changes, change this page, both of those files and `tests/test_webui.py` together, and raise `PROTOCOL`.

## Who owns what

| State | Owner | Notes |
|---|---|---|
| The open document: workflow JSON, its file path, its name | **Frontend** | Held immutably in the store. Every request that needs the workflow carries it. |
| Dirty flag | **Frontend** | Derived: the document differs from the last saved one. Pushed to Python with `set_document_state` only so the window title and the close check can use it. |
| Selection, canvas view, undo history, panel sizes | **Frontend** | Undo and redo are snapshots of the workflow, kept by the frontend. |
| The result cache (`engine.cache.Cache`) and the last run's frames | **Python** (`Bridge`) | Immutable values. A run replaces them. Previews read the cache; nothing else touches it. |
| Files: reading, writing, native dialogs, the system clipboard | **Python** | The frontend never sees a file system path it did not receive from Python. |
| Settings: theme and layout (`QSettings`), last folder, window geometry | **Python** | The frontend asks for them at start and sends changes back. |
| Running jobs and their tickets | **Python** | Jobs get their own freshly parsed copy of the workflow, so nothing is shared between threads and there are no locks. |
| What the tools are (registry, formula functions, data types) | **Python** (engine) | Fixed for the life of the process; fetched once. |

The engine (`src/workflow/engine`, `formula`, `tools`) is the source of truth. The frontend does not re-implement engine rules: it asks (`validate_expression`, `fragment_extract`, `fragment_insert`, `start_input_schemas`) or reads the registry.

## Transport

- Qt's `QWebChannel`. One object, `workflow`, registered in `window.py`. Qt's own `qwebchannel.js` is read from Qt's resources and injected into every page in the main world at document creation; the page connects with `new QWebChannel(qt.webChannelTransport, …)` (see [`web/src/bridge.ts`](../web/bridge.md)).
- **Every slot takes at most one argument, a JSON object written as text, and returns one JSON object written as text.** Text in and out keeps types exact (no `QVariant` conversion) and gives one decoding path on each side. Slots with no argument are called with nothing.
- Slots are `snake_case`. On the TypeScript side they are wrapped as camelCase promise-returning methods.
- Every slot runs on the Qt main thread and must return quickly. Anything that touches data runs as a **job** (below).
- Python-to-web events are Qt signals on the same object: `job_finished(text)`, `close_requested()` and `log_record(text)`.

## Replies and errors

Success: `{"ok": true, …payload}`.

Failure: `{"ok": false, "problems": [Problem, …]}`.

A **Problem** is the engine's `Message` made JSON, plus the text, because the templates live in Python:

```json
{
  "level": "error",
  "code": "missing_column",
  "node": "n3",
  "detail": {"column": "x"},
  "text": "Field 'x' is not in the input."
}
```

| Field | Meaning |
|---|---|
| `level` | `info`, `warning` or `error` (`engine.messages.Level`). |
| `code` | The engine's message code (see [../engine/messages.md](../engine/messages.md)), or one of the host codes below. Switch on this, never on `text`. |
| `node` | The node id the problem belongs to, or `null`. |
| `detail` | The values the template needs, JSON-safe (paths become text). |
| `text` | The rendered message. Display it as is. |

Host codes (defined in `protocol.py`, rendered there):

| Code | Detail | When |
|---|---|---|
| `bad_request` | `text` | The request is not JSON, not an object, lacks a field or has the wrong type, or the workflow is malformed. |
| `run_busy` | | `start_run` while a run is in progress. |
| `no_result` | `node`, `port` | `result_rows` for something the last run did not produce. |
| `unknown_node` | `node` | A request names a node the workflow does not have. |
| `file_write_failed` | `path`, `text` | Saving failed (permissions, missing folder). |
| `clipboard_empty` | | Defined for the clipboard; the clipboard slots currently answer `bad_fragment`. |

A **problem is data, not an exception**: a tool failing during a preview or run is a *successful* job whose result carries the problems. `ok: false` means the request itself could not be done. Unexpected Python exceptions become `engine_error` problems; no slot raises into JavaScript.

`bad_fragment` from the clipboard slots and `fragment_insert` is a **warning** (pasting something that is not tools is not an error).

## Common request fields

| Field | Used by | Meaning |
|---|---|---|
| `workflow` | everything that reads or writes the document | The workflow JSON, exactly the `.flow` file format (`engine/workflow.py`: `format`, `version`, `name`, `nodes[{id, tool, x, y, note, config}]`, `connections[{from, from_port, to, to_port}]`). |
| `path` | everything that runs or resolves files | The document's file path (as Python returned it) or `null`. Relative paths in tool settings resolve against its folder; for an unsaved document, against the process's working directory. |
| `node`, `port`, `column` | previews, schemas, values, results | Ids and names as in the workflow and the registry. |

## Slots: session and preferences

### `hello()`

```json
{"ok": true, "protocol": 2, "app": "Workflow", "version": "0.1.0",
 "startup_path": "C:/…/sales_by_region.flow", "dev": false, "platform": "win32"}
```

Call first. If `protocol` is not the page's own, stop and tell the user to rebuild. `startup_path` is the workflow given on the command line (`workflow web file.flow`) or `null`; open it with `open_workflow`.

### `registry()`

The whole tool catalogue; fetch once. All of it is derived from the engine, nothing is hand-written in the frontend.

```json
{
  "ok": true,
  "categories": ["Input & Output", "Rows", "Columns", "Clean Up", "Combine", "Group & Pivot", "JSON"],
  "tools": [Tool, …],
  "types": {"common": [...], "more": [...], "choices": ["", "Float64", …], "labels": {"Float64": "Decimal number", …}, "kinds": {"Float64": "decimal", …}},
  "conditions": {"joins": ["And", "Or"], "operators": [Operator, …], "defaults": {"text": "equals", …}, "blank": Condition},
  "type_icons": {"text": "<svg…>", "integer": "<svg…>", …},
  "functions": [{"name": "DateFormat", "category": "Date", "minimum": 2, "maximum": 2}, …]
}
```

**Tool**

| Field | Meaning |
|---|---|
| `key`, `label`, `category`, `summary` | As in `engine.tool.Tool`. `key` is what a node's `tool` holds. |
| `icon`, `svg` | The icon file name and its SVG text (`currentColor` strokes, `viewBox 0 0 24 24`). Draw it in a tile tinted by the category colour. |
| `inputs`, `outputs` | `[Port]`, in display order. |
| `sink_port` | The input port whose data a sink tool (Write File) writes, else `null`. A preview of a sink shows that port's data. |
| `settings` | `[Setting]`, in display order. |
| `dynamic` | True when the tool works out values or suggestions from its settings (Read File, Write File): ask `start_tool_state` while its settings are edited. |

**Port**: `{name, label, multiple, optional, mark}`. `multiple` accepts several wires; `optional` may stay unconnected; `mark` is the one-letter tag to draw beside ports when a side has several.

**Setting**

| Field | Meaning |
|---|---|
| `key`, `label` | The key in a node's `config`, and the label. |
| `kind` | `text`, `multiline`, `integer`, `number`, `boolean`, `choice`, `file_open`, `file_save`, `column`, `columns`, `expression`, `table`, `conditions`. |
| `default` | The setting's declared default. |
| `initial` | What a new node gets: `default`, or `[]` for the list kinds (`columns`, `table`, `conditions`). Use this to fill a new node's `config`. |
| `choices`, `labels` | For `choice`: the stored values, and (when present) a map from stored value to display label. |
| `port` | For `column`, `columns`, `expression` and `conditions`, and for `table` cells of those kinds: the **input port** whose schema supplies the field names. Empty text when not used. |
| `columns` | For `table`: the settings of one row's cells (each a Setting, nested kinds allowed). |
| `file_filter` | For `file_open` / `file_save`: a Qt filter string, e.g. `Data files (*.csv *.parquet);;All files (*)`. Pass it to `pick_file`. |
| `minimum` | For `integer`: the smallest allowed value, or `null` when the setting declares none. |
| `visible_when` | `[key, value]`: show this setting only while `config[key]` equals `value` (or is one of the values when `value` is a list); or `null`. A node's config is the stored `config` over the `initial` values, with a dynamic tool's state `values` over that. |
| `also_when` | A second condition of the same shape; both must hold. |
| `suggest` | For `text`: offer the `choices` the tool state gives for this key as suggestions, while still accepting any text. |
| `secret` | For `text`: hide what is typed (passwords, API keys). |
| `extra_fields` | Extra field names an editor offers besides the input's columns (empty when unused). |
| `row_references` | For `expression`: row references such as `[Row-1:Field]` are allowed (Formula Across Rows); pass it to `validate_expression`. |

**Types**: `common` and `more` are the data type names (`COMMON_TYPES`, `MORE_TYPES`) in menu order, `choices` is the type picker list with `""` ("Keep as is") first, `labels` maps each to its friendly name, and `kinds` maps each to its type-icon kind (the key into `type_icons`).

**Conditions** (`workflow.tools.conditions`) is everything the Conditions editor and the column filters need, so the frontend never restates the operator table:

| Field | Meaning |
|---|---|
| `joins` | `["And", "Or"]`: the value of a condition's `join`. |
| `operators` | `[Operator]` in menu order. `key` is what a condition's `operator` stores; `label` is the text (`"is greater than"`); `date_label` replaces it for the `date` family (`"is after"`) or is `""`; `families` lists the families it applies to (`text`, `number`, `date`, `true/false`, `other`); `arity` is `none`, `one`, `two` or `list` (how many values it takes: a list is chosen from the distinct values); `value_family` is the family the *value* has when it differs from the field's (`in_last_days` takes a `number`), else `null`; `negative` is true for the `not …` forms. |
| `defaults` | The operator a field of each family starts with (`is_true` for `true/false`, else `equals`). |
| `blank` | A new condition row: `{join, field, operator, value, value2, values}`. |

A condition row is `{"join": "And", "field": "status", "operator": "one_of", "value": "", "value2": "", "values": ["shipped"]}`; the engine parses `value`, `value2` and `values` by the field's type when the tool runs. **Functions** are the formula functions sorted by name; `maximum` is `null` for "any number of arguments".

### `load_preferences()` and `save_preferences(request)`

```json
{"ok": true, "theme": "light", "layout": null}
```

`theme` is `light` or `dark`. `layout` is an opaque JSON value owned by the frontend (panel sizes); `null` until it has saved one. `save_preferences` takes `{"theme"?: "light"|"dark", "layout"?: any}` and changes only the keys it carries (`"layout": null` clears it). Stored in `QSettings("Workflow", "WebDesigner")`, separate from the Qt designer's settings.

### `set_document_state({name, path, dirty})` and `close_window()`

The frontend reports the document whenever one of the three changes. The host shows `● name — Workflow` as the window title and remembers `dirty`.

When the user closes the window while `dirty` is true, the host **ignores** the close and emits `close_requested`. The frontend runs its save prompt (`ask_save_changes`, saving if asked) and, if the user did not cancel, calls `close_window()`, which closes for real. With a clean document the window just closes.

## Slots: files and dialogs

### `new_workflow()`

`{"ok": true, "path": null, "name": "Untitled", "workflow": {empty workflow}}`.

### `open_workflow({path?, current?})`

With `path`, loads that file. Without it, shows the native Open dialog starting in the folder of `current` (the open document's path), or the last folder used.

```json
{"ok": true, "cancelled": false, "path": "C:/…/sales.flow", "name": "sales", "workflow": {…}}
```

`{"ok": true, "cancelled": true}` when the dialog was cancelled. A file that is not a workflow is `{"ok": false, "problems": [not_a_workflow]}`.

### `save_workflow({workflow, path})` and `save_workflow_as({workflow, path})`

`save_workflow` writes to `path`, or shows the native Save dialog when `path` is `null`. `save_workflow_as` always shows it, starting at `path`. A missing `.flow` suffix is added. The saved file's `name` is the file stem.

```json
{"ok": true, "cancelled": false, "path": "C:/…/copy.flow", "name": "copy"}
```

The frontend then marks its current workflow as saved and takes the new `path` and `name`. Cancelling gives `cancelled: true` and changes nothing.

### `export_fabric({workflow, path})`

Exports the workflow as a Microsoft Fabric PySpark notebook ([../spark/README.md](../spark/README.md)). It builds the notebook first: if any node cannot be exported (a required setting is empty, an input is not connected, a formula is wrong), the reply is `{"ok": false, "problems": [...]}` with one problem per node, each carrying its `node`. Otherwise it shows the native Save dialog, starting at `<document folder>/<workflow name>.ipynb`, adds `.ipynb` when the chosen name has no suffix, and writes the notebook as UTF-8 JSON.

```json
{"ok": true, "cancelled": false, "path": "C:/…/sales.ipynb"}
```

`cancelled: true` when the dialog was cancelled. A write failure is `file_write_failed`. Relative paths in tool settings are taken relative to `path`'s folder, as a run takes them.

### `ask_save_changes({name})`

Native Save / Discard / Cancel box: `{"ok": true, "choice": "save" | "discard" | "cancel"}`. For `save` the frontend saves and continues only if that succeeded and was not cancelled.

### `pick_file({kind, title?, filter?, current?, path})`

The native file picker behind `file_open` and `file_save` settings. `kind` is `open` or `save`; `filter` is the setting's `file_filter`; `current` is the setting's current value; `path` is the document path.

```json
{"ok": true, "cancelled": false, "path": "data/orders.csv"}
```

The returned `path` is **relative to the workflow's folder with forward slashes** when the file is inside it, otherwise absolute. Store it in the config as is.

## Slots: engine queries

### `validate_expression({expression, columns?, row_references?})`

Compiles a formula without running it. `columns` is the list of field names it may use (`null` or empty: do not check fields).

```json
{"ok": true, "valid": false, "empty": false,
 "problem": {"level": "error", "code": "formula_unknown_field", "node": null, "detail": {"field": "b", "position": 0}, "text": "Field 'b' is not in the input."}}
```

An empty expression is `{"valid": true, "empty": true, "problem": null}`.

### `validate_conditions({conditions, field, type})`

Checks filter conditions the way the engine will run them, for the "Filter rows" dialog of a column menu. `field` is the column's name and `type` its engine type name (`Frame.columns[].type`; `""` for a type with no name), so the condition values are parsed against that one column's type.

```json
{"ok": true, "valid": false,
 "problem": {"level": "error", "code": "bad_value", "node": null, "detail": {"value": "soon", "kind": "date", "field": "order_date"}, "text": "…"}}
```

`valid` is true and `problem` `null` when every row compiles. The problems are the engine's (`bad_value`, `missing_value`, `operator_not_for_type`, `missing_column`, `unknown_operator`).

### `fragment_extract({workflow, ids})` and `fragment_insert({workflow, fragment, dx, dy})`

Copy and paste logic from `engine/workflow.py`, so ids and wiring rules stay the engine's. `extract` returns `{"fragment": {...}}` holding the nodes with those ids and the connections among them. `insert` returns `{"workflow": {...}, "ids": [...]}`: the workflow with the fragment's nodes added under fresh ids (moved by `dx`, `dy`, configs copied) and the connections between them re-created, and the new ids in fragment order. Anything that is not a fragment is a `bad_fragment` warning.

### `clipboard_write({fragment})` and `clipboard_read()`

The **system clipboard**. `write` puts the fragment on it as JSON text plus the custom type `application/x-workflow-fragment`. `read` returns `{"fragment": {...}}` when the clipboard holds a fragment (in the custom type or as plain text), otherwise a `bad_fragment` warning. Copy is `fragment_extract` then `clipboard_write`; paste is `clipboard_read`, then `fragment_insert`.

## Jobs: anything that reads data

A job is started by a `start_*` slot, which returns at once, then finishes on a worker thread (`QThreadPool`) and reports through the `job_finished` signal.

1. `start_*` returns `{"ok": true, "ticket": 7}`, or `{"ok": false, "problems": […]}` if the request was invalid (nothing started).
2. Later, `job_finished(text)` carries one JSON object: `{"ticket": 7, "kind": "preview", "ok": true, …result}`. If the job itself crashed, `{"ticket": 7, "kind": …, "ok": false, "problems": […]}`.
3. Tickets rise by one per job, per process. The signal can overtake the reply that carries the ticket, so a client must remember results for tickets it has not seen yet ([`bridge.ts`](../web/bridge.md) does).
4. Jobs cannot be cancelled. To supersede one, start another and **ignore the older ticket**. The frontend keeps its own sequence number per kind of request for this.
5. A job reads a snapshot: the workflow is parsed afresh from the request, and the cache is the immutable value current when the job started.

Each job's `kind` and result:

### `start_preview({workflow, path, node, limit?})` → `kind: "preview"`

Runs the node and its ancestors lazily and collects only its first `limit` rows (default 500), reusing unchanged tools from the cache.

```json
{"ticket": 7, "kind": "preview", "ok": true, "node": "n3", "limit": 500, "full": false,
 "frames": {"true": Frame, "false": Frame},
 "problem": null,
 "messages": [Problem, …]}
```

`frames` has one entry per output port (for a sink, its input port); it is empty when the node, or something upstream, failed. `problem` is the one problem worth showing (the node's own error, else the first warning or error) or `null`; `messages` is everything the planning reported. `full` is always `false` for a preview.

### `start_input_schemas({workflow, path, node})` → `kind: "input_schemas"`

The columns arriving at each input port of a node, for the editors of `column`, `columns`, `expression`, `conditions` and `table` settings.

```json
{"ticket": 8, "kind": "input_schemas", "ok": true, "node": "n3",
 "schemas": {"in": [[{"name": "order_id", "dtype": "Int64", "kind": "integer", "family": "number"}, …]]}}
```

`schemas[port]` is a list, one schema per wire into that port (an Append Rows has several). A port whose upstream failed is missing. A schema column is `{name, dtype, kind, family}`; `family` is the condition family (see [Frames](#frames)).

### `start_distinct_values({workflow, path, node, port, column, limit?})` → `kind: "distinct_values"`

The distinct values of one output column, sorted with nulls first, for filter value lists.

```json
{"ticket": 9, "kind": "distinct_values", "ok": true, "node": "n1", "port": "out", "column": "status",
 "values": [null, "cancelled", "shipped"], "truncated": false}
```

`limit` defaults to 1000. `truncated` is true when there are more values than `limit` (the first `limit` are returned). Values are JSON cells (see [Frames](#frames)).

### `start_tool_state({tool, config, path})` → `kind: "tool_state"`

What a dynamic tool works out from its settings (its `state`, see [tool.md](../engine/tool.md)), such as the format of the chosen file or the sheets of a workbook. Unlike the other jobs it needs no workflow, only the tool key and the node's config.

```json
{"ticket": 10, "kind": "tool_state", "ok": true, "tool": "input",
 "values": {"source": "one", "format": "excel"}, "choices": {"sheet": ["Sales", "Costs"], "table": []}}
```

`values` are derived settings the form uses for `visible_when`, never stored in the node. `choices` are suggestions for `suggest` settings. An unknown tool gives `unknown_tool`.

### `start_run({workflow, path, scope?})` → `kind: "run"`

Runs the workflow. `scope` is a node id for **Run to here** (that node and everything upstream) or `null` for all. Refused with `run_busy` while another run is in progress.

```json
{"ticket": 10, "kind": "run", "ok": true, "scope": null, "success": true, "seconds": 0.113,
 "nodes": {"n1": {"ports": {"out": {"rows": 2000, "columns": 8}}, "reused": false, "failed": false}, …},
 "messages": [Problem, …], "cache_entries": 11}
```

- `success` is false when any message is an error.
- `nodes` has an entry for every node that produced data or failed. `ports` maps each port that produced data to its row and column counts (for a sink, its input port). `reused` is true when the tool's output came from the cache. A failed node has `failed: true` and usually no ports.
- `messages` is the engine's list in order: errors and warnings (with `node`), `written` notices from Write File, and the closing `run_complete` / `run_complete_reused` line.
- When the job finishes, **the host replaces its cache and its stored result** with the run's. `cache_entries` is the size of the new cache.

### `result_rows({node, port, offset?, limit?})`

Not a job: a sync slot that pages the stored result of the **last run**.

`{"ok": true, "node": "n1", "port": "out", "frame": Frame}` with `Frame.offset` as asked and `Frame.height` the full row count. `limit` is at most 1000 (the default). `no_result` when the last run did not produce that node and port, or there was no run, or the cache was cleared.

### `clear_cache()`

Drops the cache and the stored result: `{"ok": true, "cache_entries": 0}`. The next run recomputes everything. The frontend calls it when it loads another document.

## Log

Every [log record](../logging/records.md) the app writes is also sent to the page as the `log_record(text)` signal: one record's `data()` as JSON (`level`, `event`, `text`, `run`, `workflow`, `node`, `step`, `tool`, `rows`, `seconds`, `detail`, `failure` with `kind`, `text` and `trace`, and `at`). The page's Console tab shows them.

### `log_history()`

`{"ok": true, "records": [record, …]}`: the last 2000 records, oldest first, so a page that loads (or reloads) late still shows what happened before it connected. See [console.md](console.md).

## Frames

A **Frame** is a page of rows, built by `frames.py`:

```json
{
  "columns": [{"name": "order_date", "dtype": "Date", "kind": "date", "nested": null, "numeric": false,
               "family": "date", "type": "Date", "group": "Date", "text_tools": true, "keys": []}, …],
  "rows": [[26, "2025-02-07", null, {"a": 1}], …],
  "height": 2000,
  "offset": 0
}
```

| Field | Meaning |
|---|---|
| `columns[].name`, `dtype` | The column name and Polars dtype text (`Int64`, `Datetime(time_unit='us', time_zone=None)`, `List(Int64)`…). |
| `columns[].kind` | The type-icon kind: `text`, `category`, `record`, `list`, `integer`, `fixed`, `decimal`, `date`, `datetime`, `time`, `duration`, `bool`, `other`. `registry.type_icons[kind]` is its SVG. |
| `columns[].nested` | `record` (struct), `list` (list or array), `json` (text whose first 20 non-empty values all start with `{` or `[`), or `null`. Nested columns are shown as compact JSON and offer expand actions. |
| `columns[].numeric` | Right-align it. |
| `columns[].family` | The condition family (`text`, `number`, `date`, `true/false`, `other`): which filter operators the column offers. |
| `columns[].type` | The engine type name of the column (a key of `registry.types.labels`, e.g. `Int64`), or `""` for a type with no name (lists, records, binary). The current type in the Change type menu. |
| `columns[].group` | The Transform menu to offer: `Text`, `Number`, `Date`, `Date/Time`, `Time`, `Duration`, `True/False`, `Record`, `List`, or `""` for none. |
| `columns[].text_tools` | True when Replace values and Split by delimiter make sense (everything except records, lists and binary). |
| `columns[].keys` | The field names of a record (struct) column, else `[]`. |
| `rows` | `rows[r][c]` is column `c` of row `r`. |
| `height` | The row count of the **whole** frame the page was cut from (a preview is already cut to its limit). |
| `offset` | The index of the first row in `rows` within that frame. |

**Cell values are JSON.** `null` is a missing value. Text, booleans and numbers are as they are, with these exceptions:

| Polars value | JSON |
|---|---|
| Integer with magnitude above 2^53 − 1 | Text (digits), so no precision is lost. |
| `NaN`, `inf`, `-inf` | The text `"NaN"`, `"Infinity"`, `"-Infinity"`. |
| `Decimal` | Text (`"1.25"`). |
| `Date`, `Datetime`, `Time` | ISO 8601 text (`"2024-03-05"`, `"2024-03-05T10:30:01"`, `"10:30:00"`). |
| `Duration` | Text as Python prints it (`"1 day, 2:00:00"`). |
| `Binary` | Hex text. |
| Record (struct) | An object; its values follow these same rules. |
| List or array | An array; its values follow these same rules. |
| Anything else (objects, categories, enums) | Text. |

## Versioning

- `PROTOCOL` (an integer in `protocol.py` and `protocol.ts`) names this contract. `hello` reports the host's; the page refuses to run against another.
- Adding a slot, an optional request field or a field in a reply does not change it. Removing or changing the meaning of anything does, and so does a change to the Frame or Problem shape.
- The `.flow` file format has its own `version` (see [../engine/workflow.md](../engine/workflow.md)); the bridge passes workflows through unchanged.

## Slot index

| Slot | Request | Reply (besides `ok`) |
|---|---|---|
| `hello` | | `protocol, app, version, startup_path, dev, platform` |
| `registry` | | `categories, tools, types, type_icons, functions` |
| `load_preferences` | | `theme, layout` |
| `save_preferences` | `theme?, layout?` | |
| `set_document_state` | `name, path, dirty` | |
| `close_window` | | |
| `new_workflow` | | `path, name, workflow` |
| `open_workflow` | `path?, current?` | `cancelled, path, name, workflow` |
| `save_workflow` | `workflow, path` | `cancelled, path, name` |
| `save_workflow_as` | `workflow, path` | `cancelled, path, name` |
| `export_fabric` | `workflow, path` | `cancelled, path` |
| `ask_save_changes` | `name` | `choice` |
| `pick_file` | `kind, title?, filter?, current?, path` | `cancelled, path` |
| `validate_expression` | `expression, columns?, row_references?` | `valid, empty, problem` |
| `validate_conditions` | `conditions, field, type` | `valid, problem` |
| `fragment_extract` | `workflow, ids` | `fragment` |
| `fragment_insert` | `workflow, fragment, dx, dy` | `workflow, ids` |
| `clipboard_write` | `fragment` | |
| `clipboard_read` | | `fragment` |
| `start_preview` | `workflow, path, node, limit?` | `ticket` |
| `start_input_schemas` | `workflow, path, node` | `ticket` |
| `start_distinct_values` | `workflow, path, node, port, column, limit?` | `ticket` |
| `start_tool_state` | `tool, config, path` | `ticket` |
| `start_run` | `workflow, path, scope?` | `ticket` |
| `result_rows` | `node, port, offset?, limit?` | `node, port, frame` |
| `clear_cache` | | `cache_entries` |
| `log_history` | | `records` |

| Signal | Payload |
|---|---|
| `job_finished(text)` | One job result (see [Jobs](#jobs-anything-that-reads-data)). |
| `close_requested()` | The user closed a window with unsaved changes. |
| `log_record(text)` | One log record (see [Log](#log)). |

## `Bridge` in Python

`Bridge(settings, dialogs, startup=None, pool=None, on_document=…, on_close=…, dev=False, log=SILENT, relay=None)` is a `QObject`.

- `settings` is a `QSettings`; [preferences.md](preferences.md) wraps it. `dialogs` is a [`Dialogs`](dialogs.md) (native in the app, scripted in tests). `pool` is the `QThreadPool` jobs run on (the global one by default). `on_document(name, dirty)` and `on_close()` are how the window hears about `set_document_state` and `close_window`.
- Each slot is a thin method: `handle(text, action)` decodes the request ([protocol.md](protocol.md)), runs `action`, turns an `EngineError` or any exception into a failure reply, and encodes the result. Nothing leaks as an exception. An `EngineError` is logged at debug level; any other exception as `request_crashed` with its trace.
- `log` is the app's [`Logger`](../logging/logger.md). The bridge logs `opened`, `saved` and `exported`, a warning per export problem, and passes the logger to every job; a run gets it bound to a fresh run id and the workflow's name. `relay` is the [`LogRelay`](console.md): its `record` signal is connected to `log_record`, and `log_history` reads its history.
- Job plumbing is in [jobs.md](jobs.md). `on_finished` is a Qt slot (`@Slot(object)`), so a finished job is delivered on the main thread through the event queue; without that, the result would be handled, and the signal emitted, on the worker thread, and the web view would never see it.
- State kept: `document` (what the frontend last reported), `cache`, `result`, `running`, `ticket` and the table of `jobs` in flight.

Tests call the slots directly, with no web view, and read job results by connecting to `job_finished`: `tests/test_webui.py`.
