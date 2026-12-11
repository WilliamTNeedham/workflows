# notebook.py

Builds the Fabric notebook from a workflow.

```python
export(workflow, registry, context, emitters, cache=EMPTY) -> Exported
```

1. Plans the workflow with the engine's `plan` ([engine/executor.md](../engine/executor.md)), passing `cache` so cached sources are not read again. Any error message from planning (a cycle, an unknown tool, an input not connected, a bad setting) is returned at once as `Exported(None, messages)`. Planning gives the node order, each node's configured settings and the LazyFrame on every output port.
2. Names the outputs that are used. The name is the node's note, or else the tool's label, as an identifier (`identifier` in [code.md](code.md)). A tool with several used outputs gets `<name>_<port>` for each one (`filter_rows_true`, `filter_rows_false`). An unused output is not written at all, and a tool none of whose outputs is used still gets its first one. Names never clash with each other or with `RESERVED` (`spark`, `F`, `T`, `Window`, `json`, `pd`, `requests`, …).
3. Builds a `Step` for each node and calls the tool's emitter, `emitters[tool.key]`, with it. An `EngineError` is recorded as an error `Message` on that node, and the export carries on so every problem is reported at once.
4. If any node failed, returns `Exported(None, messages)`.
5. Turns on `.cache()` for every step whose output is read by more than one later step, except the sources (Input, Text Input, Web API).
6. Returns `Exported(notebook(...), [])`.

Before any step, `export` adds the `LOG_PARAMETERS` to the parameters: `LOG_SQL_SERVER` and `LOG_SQL_DATABASE` (empty) and `LOG_SQL_SCHEMA` (`dbo`).

`context.base_dir` is the workflow's folder. It decides how paths become Lakehouse paths.

## Step

What an emitter gets.

| Member | Is |
|---|---|
| `node`, `tool`, `config` | The node, its tool class and its configured settings. |
| `inputs` | Input port → variable names of the connected outputs. |
| `schemas` | Input port → their Polars schemas. |
| `sources` | Input port → their planned LazyFrames, for the few emitters that look at the data at export time (Parse JSON infers the JSON's structure from it). |
| `outputs`, `output_schemas`, `results` | Output port → this node's variable name, its planned schema and its planned LazyFrame. Emitters use the output schema where the result depends on the data: the types Auto Field settles on, Cross Tab's headers, Transpose Table's titles, the columns a read produces. |
| `code`, `shared`, `base`, `name` | The cell's `Code`, the export-wide `Shared` state, the workflow folder, and the node's identifier base. |
| `frame(port)` / `frames(port)` | The input variable(s), counted as used for caching. Raises `input_not_connected` when nothing is connected. |
| `schema(port)` / `schema_list(port)` | The input schema(s). |
| `has(port)` | Whether the input is connected. |
| `wants(port)` / `out(port)` / `out_schema(port)` | Whether an output is used, its variable and its schema. |
| `set(port, value)` | Writes `<output variable> = value` and records the statement for caching. |
| `local(word)` / `function(verb)` | A fresh variable (`<name>_<word>`, such as `growth_rows` for a window spec) or function name (`<verb>_<name>`, such as `read_targets_excel`). |
| `need(line)` | Adds an import line to the imports cell (`from pyspark.sql import Window`, `import pandas as pd`, …). |
| `helper(names, imports)` | Asks for helper functions from `HELPERS` by name, and the import lines they use. |
| `path(key, text)` | Adds the path as a parameter (see below) and returns its variable name. |
| `parameter(key, value)` | Adds any value (a secret, a URL) as a parameter and returns its variable name. |
| `require(key)` | The setting's value, or `missing_setting`. |

`Emit = Callable[[Step], None]`.

## Parameters

`Parameters.add(name, value)` returns an UPPER_CASE, unique variable name and records the value for the parameters cell. `lakehouse_path(text, base)` turns a path into a Lakehouse path:

- Web addresses are kept as they are.
- A relative path becomes `Files/<path>`.
- An absolute path inside `base` becomes `Files/<path relative to base>`.
- Any other absolute path becomes `Files/<file name>`.
- Separators are always `/`.

## The notebook

`notebook(title, shared, steps, logging)` copies the template from `src/workflow/assets/spark/notebook.json` and fills its cells in this order:

1. `# <workflow name>` (markdown).
2. The parameters cell, tagged `parameters`, with one `NAME = "value"` line per parameter. It is empty when the workflow has no paths or secrets.
3. The imports cell: the lines the steps asked for with `need` (`import …` lines first, then `from …` lines), then the template's `imports` list: `from pyspark.sql import functions as F` and the session settings (ANSI off, time parser policy `CORRECTED`, session time zone UTC).
4. When a step asked for helpers: `## Helpers` and one cell with the requested functions, in the asset file's order.
5. `## Logging` and one cell: `LOGGER` (the text of `src/workflow/assets/spark/logger.py` without its first line), then `log = WorkflowLog("<workflow name>", LOG_SQL_SERVER, LOG_SQL_DATABASE, LOG_SQL_SCHEMA)`. `logging` is the list of those three parameter names. See [logging.md](logging.md).
6. For each node: `## <note> (<tool label>)`, or just the label when there is no note, and its code cell, whose first line is `log.step("<note or label>", "<tool label>", "<node id>")`.
7. `## Finish` and `log.finish()`.

Cell sources are written as lists of lines, each but the last ending in `\n`, as Jupyter does.

## Helpers

`HELPERS` maps each function name to its source. They are read from `src/workflow/assets/spark/single_file.py`, which is split at its blank-line gaps after its first `# docs/…` line. The file is an asset: Workflow never imports it, and the functions run inside Fabric. They use `F`, `os`, `shutil`, `unquote` and `mssparkutils`, which the step that asks for them adds to the imports. Their names are in `RESERVED`, and so are `LOGGER_NAMES`, the names the logging cell defines (`WorkflowLog`, `log` and the logger's imports and constants).

| Function | Does |
|---|---|
| `write_single_file(frame, path, kind, mode="overwrite", **options)` | Raises `FileExistsError` first when `mode` is `errorifexists` and the file exists. Otherwise writes `frame.coalesce(1)` with `.format(kind).options(**options)` into `<path>.parts`, places the part file with `place_part`, and removes the folder, also when something failed. |
| `write_file_per_value(frame, path, field, kind, mode="overwrite", **options)` | Adds a `_file_label` column (the value as text, `(blank)` for null or empty, characters not allowed in file names replaced by `_`), and writes once with `repartition` and `partitionBy` on it into `<path>.parts`. Each `_file_label=<value>` folder's part is placed at `<stem>_<value><suffix>`, with the folder name decoded by `unquote`. |
| `place_part(folder, target, mode, header)` | `errorifexists` and an existing target raise `FileExistsError`. `append` onto an existing target copies the part files' bytes onto its end through `/lakehouse/default/`, skipping each part's first line when it has a header. Otherwise the part is moved over the target with `mssparkutils.fs.mv(…, create_path=True, overwrite=True)`. A frame with no rows and no part file gives an empty file. |

## notebook.json

| Key | Is |
|---|---|
| `notebook` | The notebook shell: nbformat 4.5, `synapse_pyspark` kernel, `spark_compute` `/trident/default`, an empty `dependencies.lakehouse` (Fabric attaches the default Lakehouse when the notebook is opened in a workspace). |
| `code`, `markdown` | The cell shells copied for every cell. |
| `imports` | The fixed lines of the imports cell. |
