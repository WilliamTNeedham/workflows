# Workflow

Workflow is a desktop tool for building data workflows visually. You drag tools onto a canvas, wire them together and configure each one. Selecting a tool previews its first rows straight away, and filters and sorts can be picked from the grid's column headers, Power Query style. Running the workflow processes all the data. It is written in Python. **Polars** does the data work and **PySide6** (Qt) draws the desktop UI.

`src/workflow/__init__.py` holds only the package version.

## Layout

| Folder | What lives there | Docs |
|---|---|---|
| `src/workflow/engine` | The workflow model, the contract every tool follows, and the executor. No UI code. | [engine/](engine/README.md) |
| `src/workflow/formula` | The expression language used by Formula and by Filter's Expression mode. It compiles to Polars expressions. | [formula/](formula/README.md) |
| `src/workflow/tools` | The built-in tools and the registry that lists them. | [tools/](tools/README.md) |
| `src/workflow/ui` | The Qt desktop designer: canvas, palette, Properties panel, live data preview, light and dark themes. | [ui/](ui/README.md) |
| `src/workflow/logging` | The logger: records, sinks (the day's log file, a stream), and hooks that log every failure in the process. The CLI, the app and its Console tab use it. | [logging/](logging/README.md) |
| `src/workflow/spark` | Export to Fabric: turns a workflow into a Microsoft Fabric notebook of specialised PySpark, one cell per step. The notebook template is `src/workflow/assets/spark/notebook.json`. | [spark/](spark/README.md) |
| `src/workflow/webui` | The Python host of the new web designer: the QWebChannel bridge, native dialogs, jobs, preferences, the window and the dev server. The bridge contract is [webui/bridge.md](webui/bridge.md). | [webui/](webui/README.md) |
| `web` | The web designer's frontend: React 19 + TypeScript on Vite, using the UiWork library. | [web/](web/README.md) |
| `src/workflow/assets` | Icons (SVG), the Qt stylesheet template and the light and dark theme colours, all loaded as files. | [ui/theme.md](ui/theme.md) |
| `src/workflow/__main__.py` | The command line: open the web designer (the default) or the Qt one, or run a workflow without a UI. | [cli.md](cli.md) |
| `tests` | Unit tests for every layer, plus an offscreen UI smoke test. | [tests.md](tests.md) |
| `examples` | Sample workflows and the data they read. | [below](#examples) |

## How it fits together

```
 .flow file (JSON) ──► Workflow (nodes + connections)
                          │
                          ▼
   executor.plan(): for each node in dependency order,
                    Tool.build(config, inputs) -> lazy Polars frames
                          │
                          ▼
   executor.run():  pl.collect_all(every output)   (shared subplans run once)
                    Tool.sink(...) for Output tools
                          │
                          ▼
   RunResult: one DataFrame per node output + messages
```

- **The engine never imports the UI.** You can run any workflow headless: `workflow run file.flow`.
- **Tools describe their own settings.** The configuration panel is generated from that description, so a new tool needs no UI code.
- **Errors are data.** An `EngineError` carries a code and its details. The text is produced only when it is displayed (see [engine/messages.md](engine/messages.md)).
- **No shared mutable state.** Runs and previews work on a deep copy of the workflow in a worker thread. The result is handed back through a Qt signal, so no locks are needed.
- **Unchanged tools are reused.** Each run keeps every tool's output under a key of its settings, inputs and source files ([engine/cache.md](engine/cache.md)). The next run, and every preview, reuses what hasn't changed.
- **Previews read only what they show.** `executor.preview` plans just the selected tool and its ancestors and collects its first 500 rows.

## Getting started

```
python -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\workflow design examples\sales_by_region.flow
```

That opens the Qt designer. The new **web designer** is what plain `workflow` opens:

```
.venv\Scripts\workflow web examples\sales_by_region.flow
```

It needs no Node.js: the built UI is committed in `src/workflow/webui/static` and is what `workflow` opens. After changing `web/src`, run `npm run build` in `web/` and commit the new build. To work on the frontend live, `workflow web --dev` installs `web/`'s packages if needed and starts the Vite dev server, or run `npm run dev` yourself and start `WORKFLOW_WEB_DEV=http://localhost:5173 workflow web`. See [cli.md](cli.md) and [web/README.md](web/README.md).

Shortcuts in the designer:

| Shortcut | Action |
|---|---|
| F5 / Ctrl+R | Run |
| Shift+F5 | Run to here: the selected tool and everything before it |
| Ctrl+Z / Ctrl+Y (or Ctrl+Shift+Z) | Undo / redo |
| Ctrl+X / Ctrl+C / Ctrl+V | Cut / copy / paste tools (paste lands at the mouse) |
| Ctrl+A | Select all tools |
| Ctrl+D | Duplicate the selected tools |
| F2 / double-click a tool | Rename the tool in place |
| Delete | Delete the selected tools or wires |
| Ctrl+0 | Zoom to fit |
| Right-click | Tool menu (Run to here, rename, cut, copy, duplicate, delete) or canvas menu (paste, select all) |
| Ctrl+wheel | Zoom |
| Drag empty canvas / middle-drag | Pan |
| Ctrl+drag or Shift+drag empty canvas | Select with a box |
| Drag a panel's title | Move, tab or float the panel (View → Reset layout puts them back) |

To connect two tools, drag from an output port (the ring on a card's right edge) to an input port (the left edge). Double-clicking a tool in the palette drops it in the middle of the view. In the Data panel, click ▾ on a column header to sort, filter, rename, change type, remove or fill that column; double-click a column name to rename it, or click its type icon to change its type. Each choice is added as a step (Filter, Sort, Select or Fill) after the selected tool, or merged into the selected tool when it is already that kind of step. View → Light/Dark theme, or the Theme button, switches themes.

## Dependencies

`polars` (data), `PySide6` (UI), `fastexcel` (read Excel), `xlsxwriter` (write Excel) and `requests` (API Input). They are listed in `pyproject.toml`. The web frontend has its own, in `web/package.json`: `react` and `react-dom`, with `vite` and `typescript` for development.

## Examples

`examples/` holds workflows and the data they read in `examples/data`. Paths in a workflow are relative to the `.flow` file, and outputs are written to `examples/output` (not tracked). Open one with `workflow design examples\<name>.flow` or run it with `workflow run`.

| Workflow | Sources | What it shows |
|---|---|---|
| `sales_by_region.flow` | `orders.csv` (2,000 orders), `regions.csv` | The basics. Tidies names, keeps shipped orders (a Filter with one condition), computes revenue, joins in the regional managers and summarises by region against target, writing `output/sales_by_region.csv`. A Pivot branch builds a region by product revenue grid. |
| `customer_orders.flow` | `customers.json` (400 nested customers), `orders.ndjson` (1,500 orders with line items), `products.csv`, `countries.parquet`, `targets.xlsx` | Five file formats in one workflow, with nested JSON. Orders: Expand Record (shipping, payment), Expand List (`line_items`, one row per item), Expand Record again, then a Formula with `DayName`, `IsWeekend`, `Quarter`. Customers: Expand Record (address, contact), a Formula using `ListLength`, `ListJoin`, `ListContains`, `TextAfter`, and a Select that renames. Three Joins (customers with an orders-without-customer output, products, countries), USD revenue and margin, then six outputs: revenue against target from the Excel file (to Excel), country by segment (Pivot and Formula for Each Column), top 10 products (Sort and Sample), a per-customer summary with a Build JSON `stats` field (to JSON), the monthly trend (Formula Across Rows growth and Running Total), and the 21 orders whose customer is unknown. |
| `events_log.flow` | `events.ndjson` (2,926 web events, `payload` is JSON text) | Log analysis. Convert Dates reads the timestamp, Parse JSON expands the `payload` text, Expand Record with a **keys** list takes only `os` and `browser` from `device`, then Sort, a Formula Across Rows for minutes since the user's previous event, a Formula and Running Total to number sessions (a gap over 30 minutes starts one), and Fill to carry the campaign down. Outputs: errors by service and code, activity per user, and events per day (Pivot). |
| `api_users.flow` | three **API Input** calls to `https://jsonplaceholder.typicode.com` (`/users`, `/posts`, `/todos` with a `completed=true` query parameter) | Reading a REST API. Expand Record twice for address and company, Formula for the email domain, posts and to-dos summarised per user and joined back, written as CSV and JSON. **Needs internet**; it is the only example that does. |

The data files are sample data made with a fixed random seed. Everything except `api_users.flow` runs offline, and `tests/test_engine.py` runs them end to end into a temporary folder.
