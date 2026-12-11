# Spark export

`src/workflow/spark` turns a workflow into a **Microsoft Fabric notebook** (`.ipynb`, `synapse_pyspark` kernel) that does the same work in PySpark. The designer's **Export to Fabric** button (top right of the header, and the File menu) calls it through the bridge slot `export_fabric` ([webui/bridge.md](../webui/bridge.md)).

Every tool and every formula function has a translation. Nothing is stubbed and nothing is refused. An export fails only for the reasons a run would fail: a required setting left empty, an input not connected, a cycle, a bad formula, or a setting the engine itself rejects.

## Files

| File | What it does | Docs |
|---|---|---|
| `code.py` | The pretty-printer: a small document tree (`Text`, `Join`, `Group`, `Infix`, `Parens`, `Comprehension`, `Chain`) that renders on one line when it fits in 100 columns and breaks Black-style when it does not. | [code.md](code.md) |
| `expr.py` | PySpark Column expressions as documents with operator precedence: `col`, `f`, `binary`, `when`, `invert`, … | [expr.md](expr.md) |
| `types.py` | Polars types → Spark SQL types and DDL schemas. | [types.md](types.md) |
| `patterns.py` | Converts chrono date formats (`%Y-%m-%d`) to Java patterns (`yyyy-MM-dd`). | [patterns.md](patterns.md) |
| `formula.py` | Translates a Workflow formula into one PySpark Column expression, typed against the input schema. | [formula.md](formula.md) |
| `notebook.py` | Plans the workflow, runs each tool's emitter and assembles the notebook. | [notebook.md](notebook.md) |
| `emitters/` | One emitter per tool, each writing specialised PySpark for that node. | [emitters.md](emitters.md) |
| `src/workflow/assets/spark/notebook.json` | The notebook template: shell, cell shells and the imports cell. | [notebook.md](notebook.md) |
| `src/workflow/assets/spark/logger.py` | `WorkflowLog`, the run logger every notebook carries: logs runs, steps, row counts and every failure to a Fabric SQL database. | [logging.md](logging.md) |
| `src/workflow/assets/spark/single_file.py` | The single-file writers (`write_single_file`, `write_file_per_value`, `place_part`), added to a notebook only when a step uses them. | [notebook.md](notebook.md) |

## How an export works

```
Workflow ──► plan(workflow)                 (the engine's own planner: order, configs,
               │                             input and output LazyFrames, schemas)
               ▼
     for each node: Step(config, input names + schemas + frames, output names + schemas)
                    emitter = EMITTERS[tool.key]; emitter(step)  ──► statements, parameters, imports
               │
               ▼
     notebook(): title · parameters cell · imports · one cell per node
               │
               ▼
     Exported(notebook | None, messages)
```

- **No helper library.** Every node becomes the PySpark that does exactly its job, specialised at export time. The planner knows every input and output schema, so the emitters write DDL read schemas, typed formulas, static `select` lists, fixed pivot headers and the columns Auto Field settles on. The only functions in a notebook are ones a step genuinely needs: file readers and writers that go through pandas (`read_…`, `write_…`), the Web API fetch (`fetch_…`), Fill's interpolation (`interpolate_…`), and the single-file writers from `single_file.py` when the workflow writes CSV, Parquet or JSON Lines.
- **Readable code.** A short step is one line (`top_10 = best_sellers_first.limit(10)`). A long one is a parenthesised method chain with one call per line, and long argument lists break one argument per line ([code.md](code.md)). Columns are passed by name where PySpark allows it (`F.sum("revenue")`), and `F.col(...)` is used only where an expression needs a Column.
- **Frames used more than once are cached.** A step whose output feeds more than one later step ends with `.cache()` (sources are not cached).
- **File paths become parameters.** Every path goes into the notebook's tagged `parameters` cell as an UPPER_CASE variable. A path inside the workflow's folder becomes `Files/<same relative path>` in the default Lakehouse. A path outside it becomes `Files/<file name>`. Web addresses are kept as they are. Pipelines can override the parameters.
- **Secrets become parameters too.** Web API tokens, passwords, keys and client secrets are written into the parameters cell rather than inline, so they can be swapped for a Key Vault lookup or a pipeline parameter.
- **Every notebook logs.** A `## Logging` cell after the imports creates `log = WorkflowLog(...)`, each step cell starts with `log.step(...)`, and a last `## Finish` cell calls `log.finish()`. Runs, steps, timings, row counts and every failure go to the SQL database named by the `LOG_SQL_*` parameters ([logging.md](logging.md)).
- **Errors are data.** An emitter raises `EngineError`. `export` catches it per node as a `Message` with the node id, and returns `Exported(None, messages)` when any node failed.

## What differs from Polars

Spark is not Polars, and a few things cannot be identical:

- **Row order.** Spark frames have no order. Order-dependent tools (Record ID, Sample, Unique, Multi-Row Formula, Running Total, Window, Fill Down/Up/Interpolate, Summarize's First/Last/Concatenate and "order of first appearance") number the rows with `F.monotonically_increasing_id()` in a `_row` column and order their windows by it. With no group fields that window has a single partition. This keeps the file's order for a single read.
- **Time of day** has no Spark type. Time values are text in `HH:mm:ss` form.
- **UInt64** becomes `decimal(20,0)`. Other unsigned types become the next wider signed type.
- **Outputs are single files, as in the engine.** CSV, Parquet and JSON Lines are written by Spark with `coalesce(1)` into a temporary `<path>.parts` folder, and `mssparkutils.fs` moves the part file to the path the user chose. "Split by" writes every value's file in one pass (`partitionBy` on a file-label column) and moves each to `<name>_<value>.<ext>`, with the engine's `(blank)` label and unsafe characters replaced. Appending copies the new rows onto the end of the existing file through the Lakehouse mount, skipping the new header. Appended text is written uncompressed, as the engine does. "Stop with an error" raises `FileExistsError`. Excel, JSON and Arrow outputs, and CSV options Spark cannot write (CRLF line endings, a byte-order mark, non-numeric quoting, time formats), go through pandas under `/lakehouse/default/`. Excel and Arrow reads also go through pandas.
- **Small differences.** Summarize's Mode uses `F.mode`, which picks any one value on a tie. Cleanse's accent removal covers the Latin ranges (U+00C0–U+024F and U+1E00–U+1EFF). `Trim` uses `F.trim`, which strips spaces only.
- **Session settings.** The imports cell turns ANSI mode off (bad casts give null, as in Polars), sets the time parser policy to `CORRECTED`, and sets the session time zone to UTC.

The notebook needs PySpark 3.5 (Fabric runtime 1.3) or later. Steps that need them also use pandas, requests and openpyxl, which the Fabric runtime ships with.
