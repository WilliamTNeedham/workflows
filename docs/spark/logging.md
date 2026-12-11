# Notebook logging (`src/workflow/assets/spark/logger.py`)

Every exported notebook logs its run to a **Fabric SQL database**. The code is an asset: Workflow never imports it. [notebook.md](notebook.md) pastes it, without its first `# docs/…` line, into the notebook's `## Logging` cell, and that cell ends with:

```python
log = WorkflowLog("<workflow name>", LOG_SQL_SERVER, LOG_SQL_DATABASE, LOG_SQL_SCHEMA)
```

Each step cell starts with `log.step("<title>", "<tool label>", "<node id>")`, and the last cell is `log.finish()`.

## Settings

The parameters cell holds `LOG_SQL_SERVER = ""`, `LOG_SQL_DATABASE = ""` and `LOG_SQL_SCHEMA = "dbo"`. Fill them in, or let a pipeline set them, from the database's **Settings → Connection strings** in Fabric: the server looks like `<name>.database.fabric.microsoft.com,1433`, and the database is the long database name shown there.

When the server or database is empty, nothing is sent anywhere else: each record is printed to the cell's output instead, after a `sql_not_set` notice. When the database cannot be reached, records are printed the same way, a `sql_unavailable` line says why, and the connection is retried after a minute.

## Connection

`pyodbc` with the newest "SQL Server" ODBC driver the runtime has (ODBC Driver 18), signed in with a Microsoft Entra token from `notebookutils.credentials.getToken("https://database.windows.net/")`. The token is passed as the driver's access-token attribute (1256), so no password is stored. The identity running the notebook (you, or the pipeline's identity) needs a user in the database that can create tables and insert, select and update rows. A failed statement reconnects once with a fresh token, so a token that expires during a long run does not stop logging.

pyodbc runs in the notebook's Python process, not in Spark, so failures are still logged when Spark itself has failed.

## Tables

Created on first use if missing (`CREATE_TABLES`), in `LOG_SQL_SCHEMA`:

**`workflow_runs`**: one row per run. `run_id` (a new GUID per run), `workflow`, `notebook`, `workspace`, `started_at`, `last_seen`, `ended_at`, `status` (`running`, `succeeded`, `failed`, `cancelled`, `stopped`, `exited`), `steps`, `failed_steps`, `context` (the whole `notebookutils.runtime.context` as JSON, including pipeline run ids when there are any).

**`workflow_log`**: one row per record. `id`, `run_id`, `logged_at` (UTC), `level`, `event`, `step`, `tool`, `node`, `rows`, `seconds`, `message`, `detail` (JSON), `error_type`, `traceback`. Indexed on `(run_id, logged_at)`.

```sql
SELECT r.workflow, r.status, r.started_at, l.logged_at, l.event, l.step, l.rows, l.seconds, l.message, l.error_type
FROM dbo.workflow_runs AS r JOIN dbo.workflow_log AS l ON l.run_id = r.run_id
WHERE r.run_id = (SELECT TOP 1 run_id FROM dbo.workflow_runs ORDER BY started_at DESC)
ORDER BY l.id;
```

## What it catches, without try/except

`WorkflowLog.install` hooks into the notebook and the interpreter. No step's code is wrapped.

| Hook | Logs |
|---|---|
| IPython `pre_run_cell` / `post_run_cell` | Every cell's time. For a step cell: `step_finished` with seconds. For a cell that raised: `step_failed` (error, with type and full traceback; the run becomes `failed`), `step_cancelled` when it was interrupted (the run becomes `cancelled`), or `notebook_exit` for an exception named `NotebookExit` or `SystemExit` (`exited`). The run row is updated each time. |
| `sys.excepthook`, `threading.excepthook`, `sys.unraisablehook` | `uncaught`, `thread_uncaught` (any thread, including Spark callback threads), `unraisable`. |
| `warnings.showwarning`, the `logging` root logger | `python_warning`, and `library` for warnings and errors from py4j, urllib3 and other libraries. |
| `SIGTERM` | `signal`, then the run is finished as `stopped`. |
| `atexit` | A session that ends while the run is still `running` (stopped from the Fabric UI, timed out) is finished as `stopped`. |
| heartbeat thread | Every 30 seconds `last_seen` is updated, on its own connection. A run killed so hard that nothing above could run stays `running` with a `last_seen` that stops moving, so a query can tell it died and roughly when. |

A failed cell still fails, so a pipeline still sees the error and **Run all** still stops there. Run the logging cell again and the new `WorkflowLog` replaces the old one's cell hooks instead of adding a second set.

## Row counts without extra Spark jobs

After a step cell finishes, every DataFrame it bound to a name is replaced in the notebook's namespace by the same DataFrame with `.observe(Observation(...), F.count(F.lit(1)).alias("rows"))`. Later steps use that version, so Spark counts the rows while it does work it was doing anyway. `finish()` collects the counts (waiting up to 5 seconds in all) and logs a `step_rows` record per DataFrame: `rows` is null, with `detail.computed` false, for one that no action ever used.

## Methods

| Method | Does |
|---|---|
| `step(name, tool, node)` | Marks the cell as that step and logs `step_started`. |
| `debug` / `info` / `warning` / `error(text, **detail)` | Free-text records (event `message`) for your own code in the notebook. |
| `finish(status=None)` | Logs the row counts, then `run_<status>`, and closes the run row. The status is `succeeded` unless a step failed or the run was cancelled. Called by the last cell; later calls do nothing. |
