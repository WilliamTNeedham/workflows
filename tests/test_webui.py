# docs/tests.md
import json
import os
import tempfile
import unittest
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import polars as pl
from PySide6.QtCore import QSettings, QThreadPool
from PySide6.QtWidgets import QApplication

from workflow.engine.messages import Level, Message
from workflow.logging.logger import Logger
from workflow.tools import REGISTRY
from workflow.webui import scheme
from workflow.webui.bridge import Bridge
from workflow.webui.console import LogRelay
from workflow.webui.dialogs import Choice, Dialogs
from workflow.webui.frames import frame_json, type_kind
from workflow.webui.protocol import PROTOCOL, decode, problem
from workflow.webui.registry_json import registry_json

APP = QApplication.instance() or QApplication([])
EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
SALES = EXAMPLES / "sales_by_region.flow"


class ScriptedDialogs(Dialogs):
    def __init__(self) -> None:
        self.opens: list[str | None] = []
        self.saves: list[str | None] = []
        self.answers: list[Choice] = []
        self.starts: list[str] = []

    def open_file(self, title: str, file_filter: str, start: str) -> str | None:
        self.starts.append(start)
        return self.opens.pop(0)

    def save_file(self, title: str, file_filter: str, start: str) -> str | None:
        self.starts.append(start)
        return self.saves.pop(0)

    def ask_save(self, name: str) -> Choice:
        return self.answers.pop(0)


def settle(bridge: Bridge) -> None:
    for _ in range(4):
        QThreadPool.globalInstance().waitForDone(30_000)
        APP.processEvents()


class BridgeCase(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.settings = QSettings(str(Path(self.folder.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.dialogs = ScriptedDialogs()
        self.titles: list[tuple[str, bool]] = []
        self.closed: list[bool] = []
        self.bridge = Bridge(
            self.settings,
            self.dialogs,
            on_document=lambda name, dirty: self.titles.append((name, dirty)),
            on_close=lambda: self.closed.append(True),
        )
        self.events: list[dict] = []
        self.bridge.job_finished.connect(lambda text: self.events.append(json.loads(text)))

    def call(self, slot, payload: dict | None = None) -> dict:
        reply = slot(json.dumps(payload)) if payload is not None else slot()
        return json.loads(reply)

    def load_sales(self) -> dict:
        reply = self.call(self.bridge.open_workflow, {"path": str(SALES)})
        self.assertTrue(reply["ok"], reply)
        return reply

    def job(self, slot, payload: dict) -> dict:
        reply = self.call(slot, payload)
        self.assertTrue(reply["ok"], reply)
        settle(self.bridge)
        found = [event for event in self.events if event["ticket"] == reply["ticket"]]
        self.assertEqual(len(found), 1)
        return found[0]


class RegistryTests(BridgeCase):
    def test_hello(self) -> None:
        reply = self.call(self.bridge.hello)
        self.assertEqual(reply["protocol"], PROTOCOL)
        self.assertIsNone(reply["startup_path"])

    def test_registry_shape(self) -> None:
        reply = self.call(self.bridge.registry)
        self.assertTrue(reply["ok"])
        self.assertEqual({tool["key"] for tool in reply["tools"]}, set(REGISTRY))
        self.assertEqual(reply["categories"][0], "Input & Output")
        join = next(tool for tool in reply["tools"] if tool["key"] == "join")
        self.assertTrue(all("mark" in port for port in join["inputs"] + join["outputs"]))
        self.assertTrue(join["svg"].startswith("<svg"))
        filtering = next(tool for tool in reply["tools"] if tool["key"] == "filter")
        conditions = next(setting for setting in filtering["settings"] if setting["key"] == "conditions")
        self.assertEqual(conditions["kind"], "conditions")
        self.assertEqual(conditions["initial"], [])
        self.assertEqual(conditions["visible_when"], ["mode", "Conditions"])
        self.assertEqual(conditions["port"], "in")
        self.assertIsNone(conditions["minimum"])

    def test_every_setting_serialises_with_every_field(self) -> None:
        keys = {"key", "label", "kind", "default", "initial", "choices", "labels", "port", "columns", "file_filter", "minimum", "visible_when", "also_when", "extra_fields", "row_references", "suggest", "secret"}
        for tool in registry_json()["tools"]:
            for setting in tool["settings"]:
                self.assertEqual(set(setting), keys, tool["key"])
                for column in setting["columns"]:
                    self.assertEqual(set(column), keys)

    def test_file_and_minimum_settings(self) -> None:
        tools = {tool["key"]: tool for tool in registry_json()["tools"]}
        path = next(setting for setting in tools["input"]["settings"] if setting["kind"] == "file_open")
        self.assertIn("csv", path["file_filter"].lower())
        self.assertTrue(any(setting["minimum"] is not None for tool in tools.values() for setting in tool["settings"]))

    def test_types_and_functions(self) -> None:
        reply = self.call(self.bridge.registry)
        self.assertIn("Int64", reply["types"]["common"])
        self.assertIn("Int32", reply["types"]["more"])
        self.assertEqual(reply["types"]["labels"]["Float64"], "Decimal number")
        names = [function["name"] for function in reply["functions"]]
        self.assertEqual(names, sorted(names))
        self.assertIn("DateFormat", names)
        self.assertTrue(all({"name", "category", "minimum", "maximum"} == set(function) for function in reply["functions"]))
        self.assertIn("text", reply["type_icons"])
        self.assertTrue(reply["type_icons"]["record"].startswith("<svg"))

    def test_conditions_catalogue(self) -> None:
        conditions = self.call(self.bridge.registry)["conditions"]
        self.assertEqual(conditions["joins"], ["And", "Or"])
        operators = {operator["key"]: operator for operator in conditions["operators"]}
        self.assertEqual(len(operators), len(conditions["operators"]))
        self.assertEqual(operators["greater"]["date_label"], "is after")
        self.assertEqual(operators["greater"]["families"], ["number", "date"])
        self.assertEqual(operators["between"]["arity"], "two")
        self.assertEqual(operators["one_of"]["arity"], "list")
        self.assertTrue(operators["not_contains"]["negative"])
        self.assertEqual(operators["in_last_days"]["value_family"], "number")
        self.assertIsNone(operators["equals"]["value_family"])
        self.assertEqual(conditions["defaults"]["true/false"], "is_true")
        self.assertEqual(conditions["defaults"]["text"], "equals")
        self.assertEqual(
            conditions["blank"], {"join": "And", "field": "", "operator": "equals", "value": "", "value2": "", "values": []}
        )

    def test_type_kinds_cover_every_type(self) -> None:
        types = self.call(self.bridge.registry)["types"]
        self.assertEqual(set(types["kinds"]), set(types["common"]) | set(types["more"]))
        self.assertEqual(types["kinds"]["Float64"], "decimal")
        self.assertEqual(types["kinds"]["Decimal"], "fixed")
        self.assertEqual(types["kinds"]["Datetime"], "datetime")
        self.assertTrue(set(types["kinds"].values()) <= set(self.call(self.bridge.registry)["type_icons"]))

    def test_registry_is_json_safe(self) -> None:
        json.dumps(registry_json(), allow_nan=False)


class DocumentTests(BridgeCase):
    def test_new_workflow(self) -> None:
        reply = self.call(self.bridge.new_workflow)
        self.assertEqual(reply["workflow"]["format"], "workflow.workflow")
        self.assertEqual(reply["workflow"]["nodes"], [])

    def test_open_by_path(self) -> None:
        reply = self.load_sales()
        self.assertEqual(reply["name"], "sales_by_region")
        self.assertFalse(reply["cancelled"])
        self.assertTrue(reply["workflow"]["nodes"])
        self.assertTrue(Path(reply["path"]).is_absolute())

    def test_open_with_dialog_and_cancel(self) -> None:
        self.dialogs.opens = [None, str(SALES)]
        self.assertTrue(self.call(self.bridge.open_workflow, {})["cancelled"])
        reply = self.call(self.bridge.open_workflow, {})
        self.assertFalse(reply["cancelled"])
        self.assertEqual(self.settings.value("folder"), str(SALES.parent))

    def test_open_bad_file_is_a_problem(self) -> None:
        bad = Path(self.folder.name) / "bad.flow"
        bad.write_text("not json", encoding="utf-8")
        reply = self.call(self.bridge.open_workflow, {"path": str(bad)})
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["problems"][0]["code"], "not_a_workflow")
        self.assertEqual(reply["problems"][0]["level"], "error")
        self.assertIn("is not a workflow file", reply["problems"][0]["text"])

    def test_save_as_choose_and_cancel(self) -> None:
        workflow = self.load_sales()["workflow"]
        target = Path(self.folder.name) / "copy"
        self.dialogs.saves = [None, str(target)]
        self.assertTrue(self.call(self.bridge.save_workflow_as, {"workflow": workflow, "path": None})["cancelled"])
        reply = self.call(self.bridge.save_workflow_as, {"workflow": workflow, "path": None})
        self.assertEqual(Path(reply["path"]), target.with_suffix(".flow").resolve())
        self.assertEqual(reply["name"], "copy")
        saved = json.loads(target.with_suffix(".flow").read_text(encoding="utf-8"))
        self.assertEqual(saved["name"], "copy")
        self.assertEqual(len(saved["nodes"]), len(workflow["nodes"]))

    def test_export_fabric_writes_a_notebook(self) -> None:
        workflow = self.load_sales()["workflow"]
        target = Path(self.folder.name) / "sales"
        self.dialogs.saves = [None, str(target)]
        self.assertTrue(self.call(self.bridge.export_fabric, {"workflow": workflow, "path": str(SALES)})["cancelled"])
        self.assertEqual(Path(self.dialogs.starts[0]), SALES.parent.resolve() / "sales_by_region.ipynb")
        reply = self.call(self.bridge.export_fabric, {"workflow": workflow, "path": str(SALES)})
        self.assertTrue(reply["ok"], reply)
        self.assertEqual(Path(reply["path"]), target.with_suffix(".ipynb").resolve())
        notebook = json.loads(target.with_suffix(".ipynb").read_text(encoding="utf-8"))
        self.assertEqual(notebook["metadata"]["kernelspec"]["name"], "synapse_pyspark")
        tagged = [cell for cell in notebook["cells"] if "parameters" in cell["metadata"].get("tags", [])]
        self.assertEqual(len(tagged), 1)
        self.assertIn("Files/data/orders.csv", "".join(tagged[0]["source"]))

    def test_export_fabric_reports_each_node(self) -> None:
        workflow = self.call(self.bridge.new_workflow)["workflow"]
        workflow["nodes"] = [{"id": "n1", "tool": "formula", "x": 0.0, "y": 0.0, "note": "", "config": {}}]
        reply = self.call(self.bridge.export_fabric, {"workflow": workflow, "path": None})
        self.assertFalse(reply["ok"])
        self.assertEqual([(found["code"], found["node"]) for found in reply["problems"]], [("input_not_connected", "n1")])
        self.assertEqual(self.dialogs.starts, [])

    def test_save_existing_path_has_no_dialog(self) -> None:
        workflow = self.call(self.bridge.new_workflow)["workflow"]
        target = Path(self.folder.name) / "plain.flow"
        reply = self.call(self.bridge.save_workflow, {"workflow": workflow, "path": str(target)})
        self.assertFalse(reply["cancelled"])
        self.assertTrue(target.is_file())

    def test_save_without_path_asks(self) -> None:
        workflow = self.call(self.bridge.new_workflow)["workflow"]
        target = Path(self.folder.name) / "asked.flow"
        self.dialogs.saves = [str(target)]
        self.call(self.bridge.save_workflow, {"workflow": workflow, "path": None})
        self.assertTrue(target.is_file())

    def test_save_failure_is_data(self) -> None:
        workflow = self.call(self.bridge.new_workflow)["workflow"]
        reply = self.call(self.bridge.save_workflow, {"workflow": workflow, "path": str(Path(self.folder.name) / "no" / "such" / "x.flow")})
        self.assertFalse(reply["ok"])
        self.assertEqual(reply["problems"][0]["code"], "file_write_failed")

    def test_malformed_workflow_and_request(self) -> None:
        reply = self.call(self.bridge.save_workflow, {"workflow": {"nodes": [{"id": "n1"}]}, "path": None})
        self.assertEqual(reply["problems"][0]["code"], "bad_request")
        self.assertFalse(json.loads(self.bridge.save_workflow("[1]"))["ok"])
        self.assertFalse(json.loads(self.bridge.save_workflow("{oops"))["ok"])

    def test_ask_save_changes(self) -> None:
        self.dialogs.answers = [Choice.DISCARD]
        self.assertEqual(self.call(self.bridge.ask_save_changes, {"name": "a"})["choice"], "discard")

    def test_document_state_and_close(self) -> None:
        self.call(self.bridge.set_document_state, {"name": "a", "path": None, "dirty": True})
        self.assertEqual(self.titles, [("a", True)])
        self.assertTrue(self.bridge.document.dirty)
        self.call(self.bridge.close_window)
        self.assertEqual(self.closed, [True])
        self.assertFalse(self.bridge.document.dirty)

    def test_pick_file_is_relative_to_the_workflow(self) -> None:
        self.dialogs.opens = [str(EXAMPLES / "data" / "regions.csv"), str(Path(self.folder.name) / "other.csv"), None]
        inside = self.call(self.bridge.pick_file, {"kind": "open", "path": str(SALES)})
        self.assertEqual(inside["path"], "data/regions.csv")
        outside = self.call(self.bridge.pick_file, {"kind": "open", "path": str(SALES)})
        self.assertTrue(Path(outside["path"]).is_absolute())
        self.assertTrue(self.call(self.bridge.pick_file, {"kind": "open", "path": str(SALES)})["cancelled"])
        self.assertTrue(self.dialogs.starts[0].replace("\\", "/").endswith("examples"))

    def test_preferences_round_trip(self) -> None:
        self.assertEqual(self.call(self.bridge.load_preferences)["theme"], "light")
        self.call(self.bridge.save_preferences, {"theme": "dark", "layout": {"left": 280}})
        reply = self.call(self.bridge.load_preferences)
        self.assertEqual((reply["theme"], reply["layout"]), ("dark", {"left": 280}))
        self.call(self.bridge.save_preferences, {"theme": "nonsense"})
        self.assertEqual(self.call(self.bridge.load_preferences)["theme"], "dark")
        self.call(self.bridge.save_preferences, {"layout": None})
        self.assertIsNone(self.call(self.bridge.load_preferences)["layout"])


class ExpressionTests(BridgeCase):
    def test_valid_empty_and_invalid(self) -> None:
        good = self.call(self.bridge.validate_expression, {"expression": "[a] + 1", "columns": ["a"]})
        self.assertTrue(good["valid"])
        empty = self.call(self.bridge.validate_expression, {"expression": "  "})
        self.assertTrue(empty["empty"])
        bad = self.call(self.bridge.validate_expression, {"expression": "[b] + 1", "columns": ["a"]})
        self.assertFalse(bad["valid"])
        self.assertEqual(bad["problem"]["code"], "formula_unknown_field")
        self.assertEqual(bad["problem"]["detail"]["field"], "b")
        self.assertIn("'b'", bad["problem"]["text"])
        self.assertEqual(self.call(self.bridge.validate_expression, {"expression": "1 +"})["problem"]["code"], "formula_unexpected_end")

    def test_row_references_and_unknown_columns(self) -> None:
        self.assertTrue(self.call(self.bridge.validate_expression, {"expression": "[Row-1:a]", "columns": ["a"], "row_references": True})["valid"])
        self.assertFalse(self.call(self.bridge.validate_expression, {"expression": "[Row-1:a]", "columns": ["a"]})["valid"])
        self.assertTrue(self.call(self.bridge.validate_expression, {"expression": "[anything]"})["valid"])


class ConditionCheckTests(BridgeCase):
    def check(self, field: str, kind: str, **row) -> dict:
        condition = {"join": "And", "field": field, "operator": "equals", "value": "", "value2": "", "values": [], **row}
        return self.call(self.bridge.validate_conditions, {"conditions": [condition], "field": field, "type": kind})

    def test_valid_and_invalid_values(self) -> None:
        self.assertTrue(self.check("n", "Int64", operator="greater", value="3")["valid"])
        bad = self.check("n", "Int64", operator="greater", value="three")
        self.assertFalse(bad["valid"])
        self.assertEqual(bad["problem"]["code"], "bad_value")
        self.assertEqual(bad["problem"]["level"], "error")

    def test_missing_value_and_dates(self) -> None:
        self.assertEqual(self.check("n", "Float64", value="")["problem"]["code"], "missing_value")
        self.assertTrue(self.check("d", "Date", operator="is_null")["valid"])
        self.assertTrue(self.check("d", "Date", operator="greater", value="2024-03-05")["valid"])
        self.assertFalse(self.check("d", "Date", operator="greater", value="soon")["valid"])
        self.assertTrue(self.check("s", "String", operator="contains", value="x")["valid"])
        self.assertTrue(self.check("flag", "Boolean", operator="is_true")["valid"])

    def test_operator_must_fit_the_type(self) -> None:
        self.assertEqual(self.check("n", "Int64", operator="contains", value="x")["problem"]["code"], "operator_not_for_type")
        self.assertEqual(self.check("x", "", operator="equals", value="a")["valid"], True)


class FragmentTests(BridgeCase):
    def test_extract_insert_and_clipboard(self) -> None:
        workflow = self.load_sales()["workflow"]
        ids = [node["id"] for node in workflow["nodes"][:3]]
        fragment = self.call(self.bridge.fragment_extract, {"workflow": workflow, "ids": ids})["fragment"]
        self.assertEqual(fragment["format"], "workflow.fragment")
        self.assertEqual(len(fragment["nodes"]), 3)
        inserted = self.call(self.bridge.fragment_insert, {"workflow": workflow, "fragment": fragment, "dx": 10, "dy": 20})
        self.assertEqual(len(inserted["ids"]), 3)
        self.assertFalse(set(inserted["ids"]) & set(ids))
        self.assertEqual(len(inserted["workflow"]["nodes"]), len(workflow["nodes"]) + 3)
        self.assertEqual(self.call(self.bridge.clipboard_write, {"fragment": fragment})["ok"], True)
        self.assertEqual(self.call(self.bridge.clipboard_read)["fragment"], fragment)

    def test_bad_fragments_are_warnings(self) -> None:
        reply = self.call(self.bridge.clipboard_write, {"fragment": {"format": "x"}})
        self.assertEqual(reply["problems"][0]["code"], "bad_fragment")
        self.assertEqual(reply["problems"][0]["level"], "warning")
        workflow = self.call(self.bridge.new_workflow)["workflow"]
        reply = self.call(self.bridge.fragment_insert, {"workflow": workflow, "fragment": {}})
        self.assertEqual(reply["problems"][0]["code"], "bad_fragment")


class JobTests(BridgeCase):
    def test_preview_with_ticket(self) -> None:
        reply = self.load_sales()
        result = self.job(self.bridge.start_preview, {"workflow": reply["workflow"], "path": reply["path"], "node": "n2", "limit": 25})
        self.assertEqual((result["kind"], result["node"], result["limit"]), ("preview", "n2", 25))
        self.assertTrue(result["ok"])
        frame = result["frames"]["out"]
        self.assertEqual(len(frame["rows"]), 25)
        self.assertEqual(frame["height"], 25)
        self.assertEqual(frame["columns"][0]["name"], "order_id")
        self.assertIsNone(result["problem"])

    def test_preview_of_a_filter_has_two_ports(self) -> None:
        reply = self.load_sales()
        result = self.job(self.bridge.start_preview, {"workflow": reply["workflow"], "path": reply["path"], "node": "n3"})
        self.assertEqual(set(result["frames"]), {"true", "false"})

    def test_preview_error_is_data(self) -> None:
        reply = self.load_sales()
        workflow = reply["workflow"]
        workflow["nodes"][0]["config"]["path"] = "data/missing.csv"
        result = self.job(self.bridge.start_preview, {"workflow": workflow, "path": reply["path"], "node": "n1"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["frames"], {})
        self.assertEqual(result["problem"]["code"], "file_not_found")
        self.assertEqual(result["problem"]["node"], "n1")
        self.assertIn("File not found", result["problem"]["text"])

    def test_unknown_node_and_missing_fields(self) -> None:
        reply = self.load_sales()
        bad = self.call(self.bridge.start_preview, {"workflow": reply["workflow"], "node": "zzz"})
        self.assertEqual(bad["problems"][0]["code"], "unknown_node")
        self.assertEqual(self.call(self.bridge.start_preview, {"workflow": reply["workflow"]})["problems"][0]["code"], "bad_request")

    def test_input_schemas(self) -> None:
        reply = self.load_sales()
        result = self.job(self.bridge.start_input_schemas, {"workflow": reply["workflow"], "path": reply["path"], "node": "n3"})
        columns = result["schemas"]["in"][0]
        self.assertEqual(columns[0], {"name": "order_id", "dtype": "Int64", "kind": "integer", "family": "number"})
        self.assertTrue(any(column["kind"] == "date" for column in columns))

    def test_distinct_values(self) -> None:
        reply = self.load_sales()
        result = self.job(
            self.bridge.start_distinct_values,
            {"workflow": reply["workflow"], "path": reply["path"], "node": "n1", "port": "out", "column": "status", "limit": 2},
        )
        self.assertEqual(len(result["values"]), 2)
        self.assertTrue(result["truncated"])
        everything = self.job(
            self.bridge.start_distinct_values,
            {"workflow": reply["workflow"], "path": reply["path"], "node": "n1", "port": "out", "column": "status"},
        )
        self.assertFalse(everything["truncated"])
        self.assertIn("shipped", everything["values"])

    def test_run_scope_and_cache(self) -> None:
        reply = self.load_sales()
        request = {"workflow": reply["workflow"], "path": reply["path"]}
        first = self.job(self.bridge.start_run, {**request, "scope": "n4"})
        self.assertEqual(first["kind"], "run")
        self.assertTrue(first["success"], first["messages"])
        self.assertEqual(first["scope"], "n4")
        self.assertEqual(set(first["nodes"]), {"n1", "n2", "n3", "n4"})
        self.assertEqual(first["nodes"]["n1"]["ports"]["out"]["rows"], 2000)
        self.assertFalse(first["nodes"]["n1"]["reused"])
        self.assertEqual(first["messages"][-1]["code"], "run_complete")
        self.assertEqual(first["cache_entries"], 4)
        self.assertEqual(len(self.bridge.cache), 4)
        second = self.job(self.bridge.start_run, {**request, "scope": "n4"})
        self.assertTrue(all(node["reused"] for node in second["nodes"].values()))
        self.assertEqual(second["messages"][-1]["code"], "run_complete_reused")
        page = self.call(self.bridge.result_rows, {"node": "n1", "port": "out", "offset": 10, "limit": 5})
        self.assertEqual(len(page["frame"]["rows"]), 5)
        self.assertEqual(page["frame"]["offset"], 10)
        self.assertEqual(page["frame"]["height"], 2000)
        self.assertEqual(self.call(self.bridge.result_rows, {"node": "n9", "port": "out"})["problems"][0]["code"], "no_result")
        self.assertEqual(self.call(self.bridge.clear_cache)["cache_entries"], 0)
        self.assertEqual(len(self.bridge.cache), 0)
        self.assertEqual(self.call(self.bridge.result_rows, {"node": "n1", "port": "out"})["problems"][0]["code"], "no_result")

    def test_run_failure_and_busy(self) -> None:
        reply = self.load_sales()
        workflow = reply["workflow"]
        workflow["nodes"][0]["config"]["path"] = "data/missing.csv"
        request = {"workflow": workflow, "path": reply["path"], "scope": "n3"}
        first = self.call(self.bridge.start_run, request)
        busy = self.call(self.bridge.start_run, request)
        self.assertEqual(busy["problems"][0]["code"], "run_busy")
        settle(self.bridge)
        result = next(event for event in self.events if event["ticket"] == first["ticket"])
        self.assertFalse(result["success"])
        self.assertTrue(result["nodes"]["n1"]["failed"])
        self.assertIn("n3", [message["node"] for message in result["messages"] if message["code"] == "skipped"])
        again = self.call(self.bridge.start_run, request)
        self.assertTrue(again["ok"])
        settle(self.bridge)

    def test_tickets_increase(self) -> None:
        reply = self.load_sales()
        request = {"workflow": reply["workflow"], "path": reply["path"], "node": "n1"}
        tickets = [self.call(self.bridge.start_preview, request)["ticket"] for _ in range(3)]
        self.assertEqual(tickets, sorted(tickets))
        settle(self.bridge)
        self.assertEqual(sorted(event["ticket"] for event in self.events), tickets)


class ConsoleTests(BridgeCase):
    def setUp(self) -> None:
        super().setUp()
        self.relay = LogRelay()
        self.streamed: list[dict] = []
        self.bridge = Bridge(self.settings, self.dialogs, log=Logger((self.relay.send,)), relay=self.relay)
        self.bridge.log_record.connect(lambda text: self.streamed.append(json.loads(text)))
        self.bridge.job_finished.connect(lambda text: self.events.append(json.loads(text)))

    def test_runs_and_crashes_reach_the_console(self) -> None:
        reply = self.load_sales()
        self.job(self.bridge.start_run, {"workflow": reply["workflow"], "path": reply["path"]})
        settle(self.bridge)

        def crash(request: object) -> dict:
            raise ZeroDivisionError("oops")

        self.assertFalse(json.loads(self.bridge.handle("", crash))["ok"])
        history = self.call(self.bridge.log_history)["records"]
        events = [record["event"] for record in history]
        for event in ("opened", "run_started", "step_finished", "run_finished", "request_crashed"):
            self.assertIn(event, events)
        crashed = history[events.index("request_crashed")]
        self.assertEqual(crashed["failure"]["kind"], "ZeroDivisionError")
        self.assertTrue(crashed["failure"]["trace"])
        self.assertEqual([record["event"] for record in self.streamed], events)
        finished = history[events.index("run_finished")]
        self.assertEqual(finished["workflow"], "sales_by_region")
        self.assertTrue(all(record["run"] == finished["run"] for record in history if record["event"] == "step_finished"))


class FrameTests(unittest.TestCase):
    def test_every_dtype(self) -> None:
        frame = pl.DataFrame(
            {
                "text": ["a", None],
                "int": [1, None],
                "big": [2**60, -(2**60)],
                "small": pl.Series([1, 2], dtype=pl.Int8),
                "unsigned": pl.Series([1, 2], dtype=pl.UInt64),
                "float": [1.5, float("nan")],
                "inf": [float("inf"), float("-inf")],
                "decimal": pl.Series([Decimal("1.25"), None], dtype=pl.Decimal(10, 2)),
                "bool": [True, None],
                "date": [date(2024, 3, 5), None],
                "datetime": [datetime(2024, 3, 5, 10, 30, 1), None],
                "time": [time(10, 30), None],
                "duration": [timedelta(days=1, hours=2), None],
                "category": pl.Series(["x", "y"], dtype=pl.Categorical),
                "binary": [b"\x01\xff", None],
                "record": [{"a": 1, "when": date(2024, 1, 2)}, None],
                "items": [[1, 2], None],
                "json": ['{"a": 1}', "[1]"],
            }
        )
        result = frame_json(frame)
        json.dumps(result, allow_nan=False)
        kinds = {column["name"]: column["kind"] for column in result["columns"]}
        self.assertEqual(
            kinds,
            {
                "text": "text", "int": "integer", "big": "integer", "small": "integer", "unsigned": "integer",
                "float": "decimal", "inf": "decimal", "decimal": "fixed", "bool": "bool", "date": "date",
                "datetime": "datetime", "time": "time", "duration": "duration", "category": "category",
                "binary": "other", "record": "record", "items": "list", "json": "text",
            },
        )
        nested = {column["name"]: column["nested"] for column in result["columns"] if column["nested"]}
        self.assertEqual(nested, {"record": "record", "items": "list", "json": "json"})
        first = dict(zip(kinds, result["rows"][0]))
        second = dict(zip(kinds, result["rows"][1]))
        self.assertEqual(first["big"], str(2**60))
        self.assertEqual(first["small"], 1)
        self.assertEqual(first["float"], 1.5)
        self.assertEqual(second["float"], "NaN")
        self.assertEqual((first["inf"], second["inf"]), ("Infinity", "-Infinity"))
        self.assertEqual(first["decimal"], "1.25")
        self.assertEqual(first["date"], "2024-03-05")
        self.assertEqual(first["datetime"], "2024-03-05T10:30:01")
        self.assertEqual(first["time"], "10:30:00")
        self.assertEqual(first["duration"], "1 day, 2:00:00")
        self.assertEqual(first["binary"], "01ff")
        self.assertEqual(first["record"], {"a": 1, "when": "2024-01-02"})
        self.assertEqual(first["items"], [1, 2])
        self.assertTrue(all(second[name] is None for name in ("text", "int", "decimal", "bool", "date", "datetime", "time", "duration", "binary", "record", "items")))
        self.assertEqual(result["height"], 2)

    def test_column_actions_metadata(self) -> None:
        frame = pl.DataFrame(
            {
                "text": ["a"],
                "number": [1.5],
                "when": [datetime(2024, 1, 2, 3, 4, 5)],
                "flag": [True],
                "record": [{"a": 1, "b": "x"}],
                "items": [[1, 2]],
                "blob": [b"ab"],
            }
        )
        columns = {column["name"]: column for column in frame_json(frame)["columns"]}
        self.assertEqual((columns["text"]["family"], columns["text"]["group"], columns["text"]["type"]), ("text", "Text", "String"))
        self.assertEqual((columns["number"]["family"], columns["number"]["group"], columns["number"]["type"]), ("number", "Number", "Float64"))
        self.assertEqual((columns["when"]["family"], columns["when"]["group"], columns["when"]["type"]), ("date", "Date/Time", "Datetime"))
        self.assertEqual((columns["flag"]["family"], columns["flag"]["group"]), ("true/false", "True/False"))
        self.assertEqual((columns["record"]["group"], columns["record"]["keys"]), ("Record", ["a", "b"]))
        self.assertEqual((columns["items"]["group"], columns["items"]["family"]), ("List", "other"))
        self.assertEqual((columns["blob"]["group"], columns["blob"]["type"]), ("", ""))
        self.assertTrue(columns["text"]["text_tools"])
        self.assertFalse(columns["record"]["text_tools"])
        self.assertFalse(columns["items"]["text_tools"])
        self.assertFalse(columns["blob"]["text_tools"])
        self.assertEqual(columns["text"]["keys"], [])

    def test_paging_and_empty(self) -> None:
        frame = pl.DataFrame({"n": list(range(10))})
        page = frame_json(frame, 4, 3)
        self.assertEqual(page["rows"], [[4], [5], [6]])
        self.assertEqual((page["height"], page["offset"]), (10, 4))
        empty = frame_json(pl.DataFrame({"n": pl.Series([], dtype=pl.Int64)}))
        self.assertEqual((empty["rows"], len(empty["columns"])), ([], 1))
        self.assertEqual(frame_json(pl.DataFrame())["columns"], [])

    def test_type_kind_of_other_types(self) -> None:
        self.assertEqual(type_kind(pl.Array(pl.Int64, 2)), "list")
        self.assertEqual(type_kind(pl.Enum(["a"])), "text")
        self.assertEqual(type_kind(pl.Float32()), "decimal")


class ProtocolTests(unittest.TestCase):
    def test_problem_shape(self) -> None:
        shaped = problem(Message(Level.ERROR, "missing_column", "n2", {"column": "x"}))
        self.assertEqual(shaped, {"level": "error", "code": "missing_column", "node": "n2", "detail": {"column": "x"}, "text": "Field 'x' is not in the input."})

    def test_paths_in_detail_become_text(self) -> None:
        shaped = problem(Message(Level.ERROR, "file_not_found", "n1", {"path": Path("a") / "b.csv"}))
        self.assertIsInstance(shaped["detail"]["path"], str)
        self.assertIn("b.csv", shaped["text"])

    def test_decode_rejects_non_objects(self) -> None:
        self.assertEqual(decode("").data, {})
        with self.assertRaises(Exception):
            decode("[1]")


class SchemeTests(unittest.TestCase):
    def test_locate_stays_inside_the_folder(self) -> None:
        from PySide6.QtCore import QUrl

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "static"
            (root / "assets").mkdir(parents=True)
            (root / "index.html").write_text("x", encoding="utf-8")
            (root / "assets" / "a.js").write_text("x", encoding="utf-8")
            (Path(folder) / "secret.txt").write_text("x", encoding="utf-8")
            self.assertEqual(scheme.locate(QUrl("workflow-app://app/"), root), (root / "index.html").resolve())
            self.assertEqual(scheme.locate(QUrl("workflow-app://app/assets/a.js"), root), (root / "assets" / "a.js").resolve())
            self.assertIsNone(scheme.locate(QUrl("workflow-app://app/../secret.txt"), root))
            self.assertIsNone(scheme.locate(QUrl("workflow-app://app/nope.js"), root))
        self.assertEqual(scheme.content_type(Path("a.js")), "text/javascript")
        self.assertEqual(scheme.content_type(Path("a.weird")), "application/octet-stream")


if __name__ == "__main__":
    unittest.main()
