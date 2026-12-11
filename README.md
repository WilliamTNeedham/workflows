# Workflow

A desktop visual data-workflow designer in pure Python: drag tools onto a canvas, wire them, and see each step's data as you build. Selecting a tool shows a live preview of its first 500 rows, and the grid's column headers offer Power Query-style sort, filter, rename, change type, remove and fill actions that turn into workflow steps. JSON parsing, record expansion and list exploding handle nested data, and API Input reads JSON from a REST API. Undo/redo, copy/paste, Run to here, and unchanged tools reused between runs. Light (Fabric) and dark (VS Code) themes. Polars does the data work (lazy plans, one combined collect); PySide6 draws the UI.

Needs Python 3.11 or later; no Node.js. Install from PyPI with `pip install polarwire`, then start it with `workflow`, or run [`run_workflow.py`](run_workflow.py) from a checkout (it works with the editor's Run button; see [docs/cli.md](docs/cli.md)). From a checkout:

```
python -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\workflow design examples\sales_by_region.flow   # open the Qt designer
.venv\Scripts\workflow web examples\sales_by_region.flow      # open the web designer (prebuilt; no Node.js)
.venv\Scripts\workflow run examples\sales_by_region.flow      # run headless
```

Plain `workflow` opens the web designer (React in a Qt web view, being built beside the Qt one; the built UI ships in `src/workflow/webui/static`, so no Node.js is needed; `workflow web --dev` runs the Vite dev server instead). See [docs/webui](docs/webui/README.md) and [docs/web](docs/web/README.md).

Tests: `cd tests && ..\.venv\Scripts\python -m unittest`

Dependencies: `polars`, `PySide6`, `fastexcel`, `xlsxwriter` and `requests` (see `pyproject.toml`).

Examples in `examples/`: `sales_by_region.flow` (the basics), `customer_orders.flow` (JSON, JSON Lines, CSV, Parquet and Excel sources joined into six reports), `events_log.flow` (log analysis with nested JSON payloads, sessions and Formula Across Rows) and `api_users.flow` (REST API calls; needs internet). Details in [docs/README.md](docs/README.md#examples).

Documentation starts at [docs/README.md](docs/README.md).

## Roadmap

Not built yet, roughly in order of value:

1. **DuckDB query layer**: a SQL tool and database inputs and outputs (Postgres and others) on top of the same lazy frames.
2. **More tools**: Fuzzy Match, Tile, Charts, Browse, XML parsing.
3. **Browse limits after a run**: keep only a sample of each tool's output when data is large (previews already read only 500 rows).
4. **Workflow constants** (parameters such as `{{run_date}}`), and annotations and containers on the canvas.
5. **Scheduling** of headless runs.
