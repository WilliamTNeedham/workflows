# docs/spark/logging.md
import atexit
import json
import logging
import signal
import struct
import sys
import threading
import time
import traceback
import uuid
import warnings
from datetime import datetime, timezone

import notebookutils
from pyspark.sql import DataFrame, Observation

SQL_AUDIENCE = "https://database.windows.net/"
SQL_ACCESS_TOKEN = 1256
HEARTBEAT_SECONDS = 30
ROWS_WAIT_SECONDS = 5
RETRY_SECONDS = 60
CREATE_TABLES = """
IF SCHEMA_ID(N'{schema}') IS NULL EXEC(N'CREATE SCHEMA [{schema}]');
IF OBJECT_ID(N'[{schema}].[workflow_runs]') IS NULL
CREATE TABLE [{schema}].[workflow_runs] (
    run_id uniqueidentifier NOT NULL PRIMARY KEY,
    workflow nvarchar(400) NOT NULL,
    notebook nvarchar(400) NULL,
    workspace nvarchar(400) NULL,
    started_at datetime2(3) NOT NULL,
    last_seen datetime2(3) NOT NULL,
    ended_at datetime2(3) NULL,
    status nvarchar(20) NOT NULL,
    steps int NOT NULL,
    failed_steps int NOT NULL,
    context nvarchar(max) NULL
);
IF OBJECT_ID(N'[{schema}].[workflow_log]') IS NULL
CREATE TABLE [{schema}].[workflow_log] (
    id bigint IDENTITY(1, 1) NOT NULL PRIMARY KEY,
    run_id uniqueidentifier NOT NULL,
    logged_at datetime2(3) NOT NULL,
    level nvarchar(10) NOT NULL,
    event nvarchar(60) NOT NULL,
    step nvarchar(400) NULL,
    tool nvarchar(100) NULL,
    node nvarchar(40) NULL,
    rows bigint NULL,
    seconds float NULL,
    message nvarchar(max) NULL,
    detail nvarchar(max) NULL,
    error_type nvarchar(200) NULL,
    traceback nvarchar(max) NULL,
    INDEX workflow_log_run (run_id, logged_at)
);
"""
INSERT_RUN = (
    "INSERT INTO [{schema}].[workflow_runs] (run_id, workflow, notebook, workspace, started_at, last_seen, status, steps, failed_steps, context)"
    " VALUES (?, ?, ?, ?, SYSUTCDATETIME(), SYSUTCDATETIME(), N'running', 0, 0, ?)"
)
UPDATE_RUN = (
    "UPDATE [{schema}].[workflow_runs] SET last_seen = SYSUTCDATETIME(), status = ?, steps = ?, failed_steps = ?,"
    " ended_at = CASE WHEN ? = 1 THEN SYSUTCDATETIME() ELSE ended_at END WHERE run_id = ?"
)
TOUCH_RUN = "UPDATE [{schema}].[workflow_runs] SET last_seen = SYSUTCDATETIME() WHERE run_id = ?"
INSERT_LOG = (
    "INSERT INTO [{schema}].[workflow_log] (run_id, logged_at, level, event, step, tool, node, rows, seconds, message, detail, error_type, traceback)"
    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)


class WorkflowLog:
    def __init__(self, workflow, server, database, schema="dbo"):
        self.run = str(uuid.uuid4())
        self.workflow = workflow
        self.server = (server or "").strip()
        self.database = (database or "").strip()
        self.schema = ((schema or "").strip() or "dbo").replace("]", "]]")
        self.status = "running"
        self.done = False
        self.steps = 0
        self.failed = 0
        self.where = ("", "", "")
        self.cell_started = None
        self.before = {}
        self.observed = []
        self.stopping = threading.Event()
        self.retry_at = 0.0
        self.connection = self.connect()
        self.prepare()
        self.install()
        self.heartbeat = threading.Thread(target=self.beat, name="workflow-log-heartbeat", daemon=True)
        self.heartbeat.start()
        self.record("info", "run_started", workflow, detail={"spark": spark.version, "application": spark.sparkContext.applicationId})

    def sql(self, text):
        return text.format(schema=self.schema)

    def connect(self):
        if not self.server or not self.database or time.monotonic() < self.retry_at:
            return None
        try:
            import pyodbc

            drivers = [name for name in pyodbc.drivers() if "SQL Server" in name]
            driver = drivers[-1] if drivers else "ODBC Driver 18 for SQL Server"
            token = notebookutils.credentials.getToken(SQL_AUDIENCE).encode("utf-16-le")
            packed = struct.pack("<I", len(token)) + token
            text = "Driver={" + driver + "};Server=" + self.server + ";Database=" + self.database + ";Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30"
            return pyodbc.connect(text, attrs_before={SQL_ACCESS_TOKEN: packed}, autocommit=True)
        except Exception as error:
            self.retry_at = time.monotonic() + RETRY_SECONDS
            self.show("error", "sql_unavailable", "Cannot reach the log database; trying again in a minute: " + repr(error))
            return None

    def execute(self, text, *values):
        if threading.current_thread() is not threading.main_thread():
            connection = self.connect()
            if connection is None:
                return False
            try:
                connection.cursor().execute(self.sql(text), *values)
                return True
            except Exception:
                return False
            finally:
                connection.close()
        for attempt in range(2):
            if self.connection is None and attempt:
                self.connection = self.connect()
            if self.connection is None:
                continue
            try:
                self.connection.cursor().execute(self.sql(text), *values)
                return True
            except Exception:
                self.connection = None
        return False

    def prepare(self):
        if self.connection is None:
            if self.server or self.database:
                return
            self.show("warning", "sql_not_set", "LOG_SQL_SERVER and LOG_SQL_DATABASE are empty, so the log is shown here only.")
            return
        context = {}
        try:
            context = dict(notebookutils.runtime.context)
        except Exception:
            context = {}
        self.execute(CREATE_TABLES)
        self.execute(
            INSERT_RUN,
            self.run,
            self.workflow,
            str(context.get("currentNotebookName", "")),
            str(context.get("currentWorkspaceName", "")),
            json.dumps(context, default=str),
        )

    def show(self, level, event, text, failure=None):
        parts = [datetime.now().strftime("%H:%M:%S"), level.upper(), event]
        step = " ".join(part for part in (self.where[2], self.where[0]) if part)
        if step:
            parts.append("[" + step + "]")
        if text:
            parts.append(text)
        if failure:
            parts.append("\n" + failure)
        print("  ".join(parts), file=sys.stderr)

    def record(self, level, event, text="", rows=None, seconds=None, detail=None, error=None, where=None):
        step, tool, node = where or self.where
        kind = trace = None
        if error is not None:
            kind = type(error).__name__
            trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
            text = text or str(error)
        values = (
            self.run,
            datetime.now(timezone.utc).replace(tzinfo=None),
            level,
            event,
            step,
            tool,
            node,
            rows,
            seconds,
            text,
            json.dumps(detail or {}, default=str),
            kind,
            trace,
        )
        if not self.execute(INSERT_LOG, *values):
            self.show(level, event, text + ("" if rows is None else "  " + format(rows, ",") + " rows"), trace)

    def update(self, ended=False):
        self.execute(UPDATE_RUN, self.status, self.steps, self.failed, 1 if ended else 0, self.run)

    def step(self, name, tool, node):
        self.where = (name, tool, node)
        self.steps += 1
        self.record("info", "step_started")

    def debug(self, text, **detail):
        self.record("debug", "message", text, detail=detail)

    def info(self, text, **detail):
        self.record("info", "message", text, detail=detail)

    def warning(self, text, **detail):
        self.record("warning", "message", text, detail=detail)

    def error(self, text, **detail):
        self.record("error", "message", text, detail=detail)

    def frames(self):
        shell = get_ipython()
        if shell is None:
            return {}
        return {name: value for name, value in shell.user_ns.items() if not name.startswith("_") and isinstance(value, DataFrame)}

    def before_cell(self, info):
        self.cell_started = time.perf_counter()
        self.before = {name: id(value) for name, value in self.frames().items()}

    def after_cell(self, result):
        seconds = time.perf_counter() - self.cell_started if self.cell_started is not None else None
        self.cell_started = None
        error = result.error_before_exec or result.error_in_exec
        if error is not None:
            if isinstance(error, KeyboardInterrupt):
                self.status = "cancelled"
                self.record("warning", "step_cancelled", "The run was stopped.", seconds=seconds, error=error)
            elif type(error).__name__ in ("NotebookExit", "SystemExit"):
                self.status = "exited"
                self.record("info", "notebook_exit", str(error), seconds=seconds)
            else:
                self.failed += 1
                self.status = "failed"
                self.record("error", "step_failed", seconds=seconds, error=error)
            self.update(ended=True)
        elif self.where[0]:
            self.record("info", "step_finished", seconds=seconds)
            self.observe()
            self.update()
        self.where = ("", "", "")

    def observe(self):
        shell = get_ipython()
        for name, value in self.frames().items():
            if self.before.get(name) == id(value):
                continue
            observation = Observation(name + "_" + uuid.uuid4().hex[:8])
            shell.user_ns[name] = value.observe(observation, F.count(F.lit(1)).alias("rows"))
            self.observed.append((self.where, name, observation))

    def count_rows(self):
        found = {}

        def fetch(index, observation):
            try:
                found[index] = observation.get.get("rows")
            except Exception:
                found[index] = None

        workers = [threading.Thread(target=fetch, args=(index, entry[2]), daemon=True) for index, entry in enumerate(self.observed)]
        for worker in workers:
            worker.start()
        deadline = time.monotonic() + ROWS_WAIT_SECONDS
        for worker in workers:
            worker.join(max(0.0, deadline - time.monotonic()))
        for index, (where, name, observation) in enumerate(self.observed):
            rows = found.get(index)
            self.record("info", "step_rows", name, rows=rows, detail={"frame": name, "computed": rows is not None}, where=where)
        self.observed = []

    def finish(self, status=None):
        if self.done:
            return
        self.done = True
        self.stopping.set()
        if status is not None:
            self.status = status
        elif self.status == "running":
            self.status = "succeeded"
        self.count_rows()
        self.record("info" if self.status == "succeeded" else "warning", "run_" + self.status, self.workflow, detail={"steps": self.steps, "failed": self.failed})
        self.update(ended=True)

    def beat(self):
        connection = None
        while not self.stopping.wait(HEARTBEAT_SECONDS):
            if connection is None:
                connection = self.connect()
            if connection is None:
                continue
            try:
                connection.cursor().execute(self.sql(TOUCH_RUN), self.run)
            except Exception:
                connection = None

    def install(self):
        shell = get_ipython()
        if shell is not None:
            for name in ("pre_run_cell", "post_run_cell"):
                for callback in list(shell.events.callbacks[name]):
                    if type(getattr(callback, "__self__", None)).__name__ == "WorkflowLog":
                        shell.events.unregister(name, callback)
            shell.events.register("pre_run_cell", self.before_cell)
            shell.events.register("post_run_cell", self.after_cell)
        earlier_thread_hook = threading.excepthook
        earlier_unraisable = sys.unraisablehook

        def uncaught(kind, error, trace):
            self.record("critical", "uncaught", error=error.with_traceback(trace))
            sys.__excepthook__(kind, error, trace)

        def uncaught_in_thread(arguments):
            if arguments.exc_value is not None:
                self.record("critical", "thread_uncaught", error=arguments.exc_value, detail={"thread": getattr(arguments.thread, "name", "")})
            earlier_thread_hook(arguments)

        def unraisable(arguments):
            self.record("error", "unraisable", arguments.err_msg or "", error=arguments.exc_value, detail={"object": repr(arguments.object)})
            earlier_unraisable(arguments)

        def warned(message, category, filename, lineno, file=None, line=None):
            self.record("warning", "python_warning", str(message), detail={"category": category.__name__, "file": filename, "line": lineno})

        def stop_signal(number, frame):
            self.record("warning", "signal", signal.Signals(number).name)
            self.finish("stopped")
            signal.signal(number, signal.SIG_DFL)
            signal.raise_signal(number)

        class Library(logging.Handler):
            def emit(handler, entry):
                error = entry.exc_info[1] if entry.exc_info else None
                self.record("error" if entry.levelno >= logging.ERROR else "warning", "library", entry.getMessage(), error=error, detail={"logger": entry.name})

        sys.excepthook = uncaught
        threading.excepthook = uncaught_in_thread
        sys.unraisablehook = unraisable
        warnings.showwarning = warned
        logging.getLogger().addHandler(Library(logging.WARNING))
        if threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGTERM, stop_signal)
        atexit.register(lambda: self.finish(None if self.status != "running" else "stopped"))
