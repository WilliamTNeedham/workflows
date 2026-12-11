# docs/tests.md
import io
import json
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from workflow.engine.executor import run
from workflow.engine.tool import Context
from workflow.engine.workflow import Connection, Workflow
from workflow.logging.logger import Logger
from workflow.logging.records import Failure, Level, Record
from workflow.logging.sinks import file_sink, stream_sink
from workflow.spark.notebook import LOGGER
from workflow.tools import REGISTRY

DATA = "name,group,score\nann,a,1\nbo,b,2\ncy,a,3"
SOURCE = str(Path(__file__).resolve().parent.parent / "src")


def caught() -> tuple[Logger, list[Record]]:
    records: list[Record] = []
    return Logger((records.append,)), records


def small() -> Workflow:
    workflow = Workflow("small")
    source = workflow.add("text_input", config={"data": DATA})
    keep = workflow.add("filter", config={"expression": "[group] = 'a'"})
    workflow.connect(Connection(source.id, "out", keep.id, "in"), True)
    return workflow


def broken(error: BaseException) -> BaseException:
    try:
        raise error
    except BaseException as raised:
        return raised


class RecordTests(unittest.TestCase):
    def test_line_and_data(self) -> None:
        record = Record(Level.INFO, "step_finished", "done", run="abcdef123", node="n2", step="Keep", rows=1234, seconds=0.5)
        line = record.line()
        for part in ("INFO", "step_finished", "run abcdef12", "[n2 Keep]", "done", "1,234 rows", "0.500s"):
            self.assertIn(part, line)
        data = json.loads(json.dumps(record.data()))
        self.assertEqual((data["rows"], data["node"], data["failure"]), (1234, "n2", None))

    def test_failures_keep_their_trace(self) -> None:
        failure = Failure.of(broken(ValueError("bad value")))
        self.assertEqual((failure.kind, failure.text), ("ValueError", "bad value"))
        self.assertTrue(any("raise error" in line for line in failure.trace))
        self.assertIn("ValueError: bad value", Record(Level.ERROR, "x", failure=failure).line())


class LoggerTests(unittest.TestCase):
    def test_bind_fills_run_and_workflow(self) -> None:
        log, records = caught()
        log.bind("run1", "flow").info("hello", answer=42)
        self.assertEqual((records[0].run, records[0].workflow, records[0].detail), ("run1", "flow", {"answer": 42}))

    def test_a_failing_sink_never_raises(self) -> None:
        records: list[Record] = []

        def broken_sink(record: Record) -> None:
            raise OSError("disk full")

        Logger((broken_sink, records.append)).warning("careful")
        self.assertEqual([record.event for record in records], ["message", "sink_failed"])
        self.assertEqual(records[1].failure.kind, "OSError")

    def test_file_and_stream_sinks(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            stream = io.StringIO()
            log = Logger((file_sink(Path(folder)), stream_sink(stream, Level.WARNING)))
            log.info("quiet")
            log.error("loud")
            written = next(Path(folder).glob("*.log")).read_text(encoding="utf-8")
            self.assertIn("quiet", written)
            self.assertIn("loud", written)
            self.assertNotIn("quiet", stream.getvalue())
            self.assertIn("loud", stream.getvalue())


class EngineLoggingTests(unittest.TestCase):
    def test_a_run_logs_every_step(self) -> None:
        workflow = small()
        log, records = caught()
        result = run(workflow, REGISTRY, Context(Path.cwd()), log=log.bind("r1", workflow.name))
        self.assertTrue(result.ok)
        events = [record.event for record in records]
        self.assertEqual(events[:3], ["run_started", "planned", "collected"])
        self.assertEqual(events[-1], "run_finished")
        steps = {record.node: record for record in records if record.event == "step_finished"}
        self.assertEqual(set(steps), set(workflow.nodes))
        keep = next(node for node in workflow.nodes.values() if node.tool == "filter")
        self.assertEqual(steps[keep.id].rows, 2)
        self.assertEqual(steps[keep.id].detail["ports"], {"true": 2, "false": 1})
        self.assertTrue(all(record.run == "r1" and record.workflow == "small" for record in records))

    def test_a_failing_step_is_logged_with_its_trace(self) -> None:
        workflow = Workflow("missing")
        workflow.add("input", config={"path": "nowhere/nothing.csv"})
        log, records = caught()
        result = run(workflow, REGISTRY, Context(Path.cwd()), log=log)
        self.assertFalse(result.ok)
        failed = next(record for record in records if record.event == "step_failed")
        self.assertEqual(failed.failure.kind, "EngineError")
        self.assertTrue(failed.failure.trace)
        self.assertIn("file_not_found", [record.event for record in records])
        self.assertEqual(records[-1].event, "run_failed")


HOOKED = """
import sys, threading, warnings
from pathlib import Path
from workflow.logging.hooks import catch_everything
from workflow.logging.logger import Logger
from workflow.logging.sinks import file_sink
folder = Path(sys.argv[1])
log = Logger((file_sink(folder),))
catch_everything(log, folder)
warnings.warn("old thing")
worker = threading.Thread(target=lambda: 1 / 0, name="worker")
worker.start()
worker.join()
raise KeyError("lost key")
"""


class HookTests(unittest.TestCase):
    def test_everything_uncaught_is_logged(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "crash-99999.txt").write_text("Windows fatal exception: access violation", encoding="utf-8")
            done = subprocess.run([sys.executable, "-c", HOOKED, folder], capture_output=True, text=True, env={"PYTHONPATH": SOURCE, "SYSTEMROOT": "C:\\Windows"})
            self.assertNotEqual(done.returncode, 0)
            written = next(Path(folder).glob("*.log")).read_text(encoding="utf-8")
            for part in ("session_died", "access violation", "started", "python_warning", "old thing", "thread_uncaught", "ZeroDivisionError", "uncaught", "KeyError: 'lost key'", "stopped"):
                self.assertIn(part, written)
            self.assertEqual(list(Path(folder).glob("crash-*.txt")), [])


class FakeEvents:
    def __init__(self) -> None:
        self.callbacks: dict[str, list[object]] = {"pre_run_cell": [], "post_run_cell": []}

    def register(self, name: str, callback: object) -> None:
        self.callbacks[name].append(callback)

    def unregister(self, name: str, callback: object) -> None:
        self.callbacks[name].remove(callback)


class FakeFrame:
    def __init__(self) -> None:
        self.observed: list[object] = []

    def observe(self, observation: object, *metrics: object) -> "FakeFrame":
        made = FakeFrame()
        made.observed.append(observation)
        return made


class FakeObservation:
    def __init__(self, name: str) -> None:
        self.name = name

    @property
    def get(self) -> dict[str, object]:
        return {"rows": 7}


class FakeColumn:
    def alias(self, name: str) -> "FakeColumn":
        return self


class FakeCursor:
    def __init__(self, statements: list[tuple[str, tuple[object, ...]]]) -> None:
        self.statements = statements

    def execute(self, text: str, *values: object) -> None:
        self.statements.append((text, values))


class FakeConnection:
    def __init__(self, statements: list[tuple[str, tuple[object, ...]]]) -> None:
        self.statements = statements

    def cursor(self) -> FakeCursor:
        return FakeCursor(self.statements)

    def close(self) -> None:
        return None


class Outcome:
    def __init__(self, error: BaseException | None = None) -> None:
        self.error_before_exec = None
        self.error_in_exec = error


class NotebookLoggerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.statements: list[tuple[str, tuple[object, ...]]] = []
        statements = self.statements
        self.shell = types.SimpleNamespace(events=FakeEvents(), user_ns={})
        context = {"currentNotebookName": "nb", "currentWorkspaceName": "ws"}
        fakes = {
            "notebookutils": types.SimpleNamespace(credentials=types.SimpleNamespace(getToken=lambda audience: "token"), runtime=types.SimpleNamespace(context=context)),
            "pyspark": types.ModuleType("pyspark"),
            "pyspark.sql": types.SimpleNamespace(DataFrame=FakeFrame, Observation=FakeObservation),
            "pyodbc": types.SimpleNamespace(drivers=lambda: ["ODBC Driver 18 for SQL Server"], connect=lambda text, attrs_before, autocommit: FakeConnection(statements)),
        }
        self.saved = {name: sys.modules.get(name) for name in fakes}
        self.hooks = (sys.excepthook, sys.unraisablehook)
        sys.modules.update(fakes)
        functions = types.SimpleNamespace(count=lambda value: FakeColumn(), lit=lambda value: value)
        spark = types.SimpleNamespace(version="3.5", sparkContext=types.SimpleNamespace(applicationId="app-1"))
        self.space: dict[str, object] = {"get_ipython": lambda: self.shell, "spark": spark, "F": functions, "__name__": "notebook"}
        exec(compile(LOGGER, "logger", "exec"), self.space)

    def tearDown(self) -> None:
        for name, module in self.saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
        sys.excepthook, sys.unraisablehook = self.hooks
        import atexit
        import logging
        import signal
        import threading
        import warnings

        threading.excepthook = threading.__excepthook__
        warnings.showwarning = warnings._showwarning_orig
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        root = logging.getLogger()
        for handler in list(root.handlers):
            if type(handler).__name__ == "Library":
                root.removeHandler(handler)
        atexit._clear()

    def cell(self, run: object, error: BaseException | None = None) -> None:
        for callback in self.shell.events.callbacks["pre_run_cell"]:
            callback(None)
        if callable(run):
            run()
        for callback in self.shell.events.callbacks["post_run_cell"]:
            callback(Outcome(error))

    def logged(self) -> list[tuple[object, ...]]:
        return [values for text, values in self.statements if "INSERT INTO [dbo].[workflow_log]" in text]

    def test_steps_rows_and_failures_go_to_sql(self) -> None:
        log = self.space["WorkflowLog"]("flow", "server.database.fabric.microsoft.com,1433", "logs", "dbo")
        log.stopping.set()
        self.assertIn("CREATE TABLE [dbo].[workflow_runs]", self.statements[0][0])
        self.assertEqual(self.statements[1][1][1:4], ("flow", "nb", "ws"))

        def first() -> None:
            log.step("Orders", "Read File", "n1")
            self.shell.user_ns["orders"] = FakeFrame()

        self.cell(first)
        self.assertEqual(len(self.shell.user_ns["orders"].observed), 1)
        self.cell(lambda: log.step("Join", "Join", "n2"), broken(ValueError("bad join")))
        self.cell(lambda: log.finish())
        events = [values[3] for values in self.logged()]
        self.assertEqual(events, ["run_started", "step_started", "step_finished", "step_started", "step_failed", "step_rows", "run_failed"])
        failed = self.logged()[4]
        self.assertEqual((failed[4], failed[6], failed[11]), ("Join", "n2", "ValueError"))
        self.assertIn("bad join", failed[12])
        rows = self.logged()[5]
        self.assertEqual((rows[4], rows[7]), ("Orders", 7))
        ended = [values for text, values in self.statements if text.startswith("UPDATE")][-1]
        self.assertEqual(ended[:4], ("failed", 2, 1, 1))

    def test_without_a_database_it_prints(self) -> None:
        shown = io.StringIO()
        with redirect_stderr(shown):
            log = self.space["WorkflowLog"]("flow", "", "", "dbo")
            log.stopping.set()
            self.cell(lambda: log.step("Orders", "Read File", "n1"), broken(KeyboardInterrupt()))
            log.finish()
        text = shown.getvalue()
        for part in ("sql_not_set", "step_cancelled", "[n1 Orders]", "run_cancelled"):
            self.assertIn(part, text)
        self.assertEqual(self.statements, [])

    def test_a_second_logger_replaces_the_first(self) -> None:
        first = self.space["WorkflowLog"]("flow", "", "", "dbo")
        second = self.space["WorkflowLog"]("flow", "", "", "dbo")
        first.stopping.set()
        second.stopping.set()
        owners = [callback.__self__ for callback in self.shell.events.callbacks["post_run_cell"]]
        self.assertEqual(owners, [second])


if __name__ == "__main__":
    unittest.main()
