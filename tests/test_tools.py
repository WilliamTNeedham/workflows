# docs/tests.md
import json
import tempfile
import threading
import unittest
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import polars as pl

from workflow.engine.cache import node_keys
from workflow.engine.messages import EngineError
from workflow.engine.tool import Context
from workflow.engine.workflow import Workflow
from workflow.tools import REGISTRY
from workflow.tools.api_input import ApiInput
from workflow.tools.append_fields import AppendFields
from workflow.tools.auto_field import AutoField
from workflow.tools.cleanse import Cleanse
from workflow.tools.cross_tab import CrossTab
from workflow.tools.date_time import TO_TEXT, DateTime
from workflow.tools.explode import Explode
from workflow.tools.fill import UP, VALUE, Fill
from workflow.tools.filter import Filter
from workflow.tools.find_replace import PATTERN, WHOLE, FindReplace
from workflow.tools.formula import Formula
from workflow.tools.input_data import InputData
from workflow.tools.join import Join
from workflow.tools.json_build import JsonBuild
from workflow.tools.json_parse import NESTED, JsonParse
from workflow.tools.multi_field_formula import ADD, MultiFieldFormula
from workflow.tools.multi_row_formula import ZEROS, MultiRowFormula
from workflow.tools.output_data import OutputData
from workflow.tools.record_id import RecordId
from workflow.tools.running_total import RunningTotal
from workflow.tools.sample import Sample
from workflow.tools.select import Select
from workflow.tools.sort import Sort
from workflow.tools.summarize import Summarize
from workflow.tools.text_input import TextInput
from workflow.tools.text_to_columns import DROP_REST, ROWS, TextToColumns
from workflow.tools.transpose import Transpose
from workflow.tools.union import Union
from workflow.tools.unique import Unique
from workflow.tools.unnest import Unnest
from support import run_tool

SALES = pl.DataFrame(
    {
        "region": ["North", "South", "North", "East", None],
        "product": ["A", "B", "B", "A", "A"],
        "amount": [10, 20, 30, 40, 50],
        "when": ["2024-01-02", "2024-01-03", "2024-02-01", "2024-02-02", "2024-03-01"],
    }
)


PAGES = {
    "1": {"items": [{"id": 1}, {"id": 2}], "meta": {"next": "/pages?page=2"}},
    "2": {"items": [{"id": 3, "extra": ["x"]}], "meta": {"next": "/pages?page=3"}},
    "3": {"items": [{"id": 4}], "meta": {"next": None}},
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def reply(self, status: int, payload: object) -> None:
        raw = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def handle_request(self) -> None:
        address = urlparse(self.path)
        query = parse_qs(address.query)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length).decode("utf-8") if length else ""
        match address.path:
            case "/list":
                self.reply(200, [{"id": 1, "a": {"x": 1}}, {"id": 2, "a": {"x": 2}, "tags": ["p", "q"]}])
            case "/wrapped":
                self.reply(200, {"data": {"rows": [{"n": 1}, {"n": 2}]}})
            case "/one":
                self.reply(200, {"id": 7, "name": "solo"})
            case "/echo":
                self.reply(
                    200,
                    {
                        "method": self.command,
                        "query": query,
                        "token": self.headers.get("X-Token"),
                        "accept": self.headers.get("Accept"),
                        "type": self.headers.get("Content-Type"),
                        "body": body,
                    },
                )
            case "/pages":
                self.reply(200, PAGES[query.get("page", ["1"])[0]])
            case "/plain":
                self.reply(200, "this is not json")
            case _:
                self.reply(404, {"error": "nope"})

    do_GET = handle_request
    do_POST = handle_request


class ApiInputTests(unittest.TestCase):
    server: ThreadingHTTPServer
    base: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = "http://127.0.0.1:" + str(cls.server.server_address[1])
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def read(self, route: str, **settings: object) -> pl.DataFrame:
        config = {"url": self.base + route, **settings}
        return run_tool(ApiInput, config)["out"]

    def code(self, route: str, **settings: object) -> EngineError:
        with self.assertRaises(EngineError) as caught:
            self.read(route, **settings)
        return caught.exception

    def test_array_response_keeps_nested_values(self) -> None:
        out = self.read("/list")
        self.assertEqual(out.columns, ["id", "a", "tags"])
        self.assertIsInstance(out.schema["a"], pl.Struct)
        self.assertEqual(out.schema["tags"], pl.List(pl.String))
        self.assertEqual(out["tags"].to_list(), [None, ["p", "q"]])

    def test_records_path_and_single_object(self) -> None:
        self.assertEqual(self.read("/wrapped", path="data.rows")["n"].to_list(), [1, 2])
        self.assertEqual(self.read("/one").rows(), [(7, "solo")])
        self.assertEqual(self.code("/wrapped", path="data.nothing").code, "missing_path")

    def test_get_with_parameters_and_headers(self) -> None:
        config = {
            "params": [{"name": "q", "value": "a b"}, {"name": "q", "value": "c"}, {"name": "", "value": "skipped"}],
            "headers": [{"name": "X-Token", "value": "secret"}],
        }
        row = self.read("/echo", **config).row(0, named=True)
        self.assertEqual((row["method"], row["token"], row["accept"]), ("GET", "secret", "application/json"))
        self.assertEqual(row["query"], {"q": ["a b", "c"]})

    def test_post_body(self) -> None:
        row = self.read("/echo", method="POST", body='{"k": 1}').row(0, named=True)
        self.assertEqual((row["method"], row["body"], row["type"]), ("POST", '{"k": 1}', "application/json"))
        ignored = self.read("/echo", method="GET", body="ignored").row(0, named=True)
        self.assertEqual(ignored["body"], "")

    def test_pagination(self) -> None:
        paged = {"path": "items", "next_path": "meta.next", "max_pages": 10}
        out = self.read("/pages", **paged)
        self.assertEqual(out["id"].to_list(), [1, 2, 3, 4])
        self.assertEqual(out["extra"].to_list(), [None, None, ["x"], None])
        limited = self.read("/pages", **{**paged, "max_pages": 2})
        self.assertEqual(limited["id"].to_list(), [1, 2, 3])
        single = self.read("/pages", path="items")
        self.assertEqual(single["id"].to_list(), [1, 2])

    def test_errors(self) -> None:
        missing = self.code("/absent")
        self.assertEqual((missing.code, missing.detail["status"]), ("http_error", 404))
        self.assertEqual(self.code("/plain").code, "bad_json")
        self.assertEqual(self.code("/list", url="").code, "missing_setting")
        with self.assertRaises(EngineError) as caught:
            run_tool(ApiInput, {"url": "http://127.0.0.1:1/x", "timeout": 2})
        self.assertEqual(caught.exception.code, "network_error")

    def test_cache_fingerprint_follows_config(self) -> None:
        def key(url: str) -> str:
            workflow = Workflow()
            node = workflow.add("api_input", 0, 0, {"url": url})
            return node_keys(workflow, REGISTRY, Context(Path.cwd()))[node.id]

        self.assertEqual(key("http://x/a"), key("http://x/a"))
        self.assertNotEqual(key("http://x/a"), key("http://x/b"))


class RegistryTests(unittest.TestCase):
    def test_every_tool_is_complete(self) -> None:
        icons = Path(__file__).resolve().parent.parent / "src" / "workflow" / "assets" / "icons"
        for key, tool in REGISTRY.items():
            self.assertEqual(key, tool.key)
            self.assertTrue((icons / tool.icon).is_file(), tool.icon)
            self.assertTrue(tool.outputs or tool.sink_port, key)


class ToolTests(unittest.TestCase):
    def test_text_input(self) -> None:
        out = run_tool(TextInput, {"data": "x,y\n1,a\n2,b"})["out"]
        self.assertEqual(out.shape, (2, 2))

    def test_select(self) -> None:
        config = {
            "fields": [
                {"field": "amount", "keep": True, "rename": "total", "type": "Float64"},
                {"field": "product", "keep": False},
                {"field": "when", "keep": True, "type": "Date"},
            ]
        }
        out = run_tool(Select, config, **{"in": SALES})["out"]
        self.assertEqual(out.columns, ["total", "when", "region"])
        self.assertEqual(out.schema["total"], pl.Float64)
        self.assertEqual(out.schema["when"], pl.Date)

    def test_select_missing_field(self) -> None:
        with self.assertRaises(EngineError) as caught:
            run_tool(Select, {"fields": [{"field": "nope"}]}, **{"in": SALES})
        self.assertEqual(caught.exception.code, "missing_column")

    def test_filter_expression_mode_and_legacy_config(self) -> None:
        out = run_tool(Filter, {"expression": "[region] = 'North'"}, **{"in": SALES})
        self.assertEqual(out["true"].height, 2)
        self.assertEqual(out["false"].height, 3)
        explicit = run_tool(Filter, {"mode": "Expression", "expression": "[amount] > 25"}, **{"in": SALES})
        self.assertEqual(explicit["true"].height, 3)

    def test_filter_conditions(self) -> None:
        def kept(*conditions: dict[str, object]) -> list[int]:
            out = run_tool(Filter, {"conditions": list(conditions)}, **{"in": SALES})
            self.assertEqual(out["true"].height + out["false"].height, SALES.height)
            return out["true"]["amount"].to_list()

        self.assertEqual(kept({"field": "region", "operator": "equals", "value": "North"}), [10, 30])
        self.assertEqual(kept({"field": "region", "operator": "not_equals", "value": "North"}), [20, 40, 50])
        self.assertEqual(kept({"field": "region", "operator": "one_of", "values": ["East", None]}), [40, 50])
        self.assertEqual(kept({"field": "region", "operator": "not_one_of", "values": ["North", "South"]}), [40, 50])
        self.assertEqual(kept({"field": "region", "operator": "begins_with", "value": "No"}), [10, 30])
        self.assertEqual(kept({"field": "region", "operator": "not_contains", "value": "th"}), [40, 50])
        self.assertEqual(kept({"field": "region", "operator": "is_empty"}), [50])
        self.assertEqual(kept({"field": "amount", "operator": "between", "value": "20", "value2": "40"}), [20, 30, 40])
        self.assertEqual(
            kept(
                {"field": "product", "operator": "equals", "value": "A"},
                {"join": "And", "field": "amount", "operator": "greater", "value": "15"},
                {"join": "Or", "field": "region", "operator": "equals", "value": "South"},
            ),
            [20, 40, 50],
        )

    def test_filter_condition_dates_and_booleans(self) -> None:
        dated = SALES.with_columns(pl.col("when").str.to_date(), flag=pl.col("amount") > 25)
        out = run_tool(Filter, {"conditions": [{"field": "when", "operator": "greater_equal", "value": "2024-02-01"}]}, **{"in": dated})
        self.assertEqual(out["true"]["amount"].to_list(), [30, 40, 50])
        out = run_tool(Filter, {"conditions": [{"field": "flag", "operator": "is_true"}]}, **{"in": dated})
        self.assertEqual(out["true"]["amount"].to_list(), [30, 40, 50])
        out = run_tool(Filter, {"conditions": [{"field": "when", "operator": "one_of", "values": ["2024-01-03"]}]}, **{"in": dated})
        self.assertEqual(out["true"]["amount"].to_list(), [20])

    def test_filter_condition_errors(self) -> None:
        def code(condition: dict[str, object]) -> str:
            with self.assertRaises(EngineError) as caught:
                run_tool(Filter, {"conditions": [condition]}, **{"in": SALES})
            return caught.exception.code

        self.assertEqual(code({"field": "amount", "operator": "greater", "value": "lots"}), "bad_value")
        self.assertEqual(code({"field": "amount", "operator": "greater", "value": ""}), "missing_value")
        self.assertEqual(code({"field": "amount", "operator": "begins_with", "value": "1"}), "operator_not_for_type")
        self.assertEqual(code({"field": "amount", "operator": "nope"}), "unknown_operator")
        self.assertEqual(code({"field": "ghost", "operator": "equals", "value": "1"}), "missing_column")
        with self.assertRaises(EngineError) as caught:
            run_tool(Filter, {"conditions": []}, **{"in": SALES})
        self.assertEqual(caught.exception.code, "missing_setting")

    def test_formula_chains(self) -> None:
        config = {
            "formulas": [
                {"field": "double", "expression": "[amount] * 2"},
                {"field": "label", "expression": "[product] + ToString([double])"},
                {"field": "day", "expression": "[when]", "type": "Date"},
            ]
        }
        out = run_tool(Formula, config, **{"in": SALES})["out"]
        self.assertEqual(out["label"].to_list()[0], "A20")
        self.assertEqual(out.schema["day"], pl.Date)

    def test_sort(self) -> None:
        config = {"fields": [{"field": "product", "order": "Ascending"}, {"field": "amount", "order": "Descending"}]}
        out = run_tool(Sort, config, **{"in": SALES})["out"]
        self.assertEqual(out["amount"].to_list(), [50, 40, 10, 30, 20])

    def test_unique(self) -> None:
        out = run_tool(Unique, {"fields": ["product"]}, **{"in": SALES})
        self.assertEqual(out["unique"]["product"].to_list(), ["A", "B"])
        self.assertEqual(out["duplicates"].height, 3)

    def test_sample_modes(self) -> None:
        def rows(mode: str, n: int) -> int:
            return run_tool(Sample, {"mode": mode, "n": n}, **{"in": SALES})["out"].height

        self.assertEqual(rows("First N", 2), 2)
        self.assertEqual(rows("Last N", 2), 2)
        self.assertEqual(rows("Skip N", 2), 3)
        self.assertEqual(rows("Every Nth", 2), 3)
        self.assertEqual(rows("Random N", 3), 3)
        self.assertEqual(rows("Random percent", 40), 2)

    def test_record_id(self) -> None:
        out = run_tool(RecordId, {"start": 100}, **{"in": SALES})["out"]
        self.assertEqual(out.columns[0], "RecordID")
        self.assertEqual(out["RecordID"].to_list(), [100, 101, 102, 103, 104])

    def test_cleanse(self) -> None:
        messy = pl.DataFrame({"t": ["  a  b ", None, None], "n": [1, None, None]})
        config = {"collapse": True, "case": "Upper", "blank_nulls": True, "zero_nulls": True}
        out = run_tool(Cleanse, config, **{"in": messy})["out"]
        self.assertEqual(out["t"].to_list(), ["A B", "", ""])
        self.assertEqual(out["n"].to_list(), [1, 0, 0])
        dropped = run_tool(Cleanse, {"drop_empty_rows": True}, **{"in": messy})["out"]
        self.assertEqual(dropped.height, 1)

    def test_join(self) -> None:
        regions = pl.DataFrame({"region": ["North", "South", "West"], "manager": ["Ann", "Bo", "Cy"]})
        config = {"keys": [{"left": "region", "right": "region"}]}
        out = run_tool(Join, config, left=SALES, right=regions)
        self.assertEqual(out["joined"].height, 3)
        self.assertIn("Right_region", out["joined"].columns)
        self.assertEqual(out["left"].height, 2)
        self.assertEqual(out["right"]["region"].to_list(), ["West"])

    def test_union(self) -> None:
        other = pl.DataFrame({"amount": [1.5], "extra": ["x"]})
        out = run_tool(Union, {}, **{"in": [SALES, other]})["out"]
        self.assertEqual(out.height, 6)
        self.assertIn("extra", out.columns)
        positional = run_tool(Union, {"mode": "By position"}, **{"in": [SALES.select("amount"), pl.DataFrame({"z": [7]})]})
        self.assertEqual(positional["out"]["amount"].to_list()[-1], 7)

    def test_summarize(self) -> None:
        config = {
            "fields": [
                {"field": "product", "action": "Group By"},
                {"field": "amount", "action": "Sum"},
                {"field": "amount", "action": "Count", "name": "n"},
            ]
        }
        out = run_tool(Summarize, config, **{"in": SALES})["out"]
        self.assertEqual(out.to_dicts(), [{"product": "A", "Sum_amount": 100, "n": 3}, {"product": "B", "Sum_amount": 50, "n": 2}])
        total = run_tool(Summarize, {"fields": [{"field": "amount", "action": "Average"}]}, **{"in": SALES})["out"]
        self.assertEqual(total["Average_amount"].to_list(), [30.0])

    def test_cross_tab(self) -> None:
        config = {"group": ["product"], "header": "region", "value": "amount", "method": "Sum"}
        out = run_tool(CrossTab, config, **{"in": SALES})["out"]
        self.assertEqual(out.columns, ["product", "North", "South", "East", "Null"])
        self.assertEqual(out.filter(pl.col("product") == "B")["North"].to_list(), [30])

    def test_transpose(self) -> None:
        out = run_tool(Transpose, {"keys": ["product"], "data": ["region", "amount"]}, **{"in": SALES})["out"]
        self.assertEqual(out.columns, ["product", "Name", "Value"])
        self.assertEqual(out.height, 10)

    def test_input_and_output_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            context = Context(Path(folder))
            for suffix in (".csv", ".parquet", ".jsonl", ".arrow", ".xlsx"):
                config = OutputData.configure({"path": "out/data" + suffix})
                OutputData.build(config, None, context)
                written = OutputData.sink(config, SALES, context)
                self.assertEqual(written["rows"], 5)
                read = InputData.build(InputData.configure({"path": "out/data" + suffix}), None, context)
                self.assertEqual(read["out"].collect().height, 5)

    def test_auto_field(self) -> None:
        raw = pl.DataFrame(
            {
                "whole": ["1", " 2", "", None],
                "decimal": ["1.5", "2", "", None],
                "mixed": ["1", "x", None, None],
                "day": ["2024-01-02", "2024-02-03", None, ""],
                "flag": ["Yes", "no", "TRUE", None],
                "code": ["007", "8", "9", "10"],
                "blank": [None, "", None, " "],
                "number": [1, 2, 3, 4],
            }
        )
        out = run_tool(AutoField, {}, **{"in": raw})["out"]
        expected = [pl.Int64, pl.Float64, pl.String, pl.Date, pl.Boolean, pl.String, pl.String, pl.Int64]
        self.assertEqual(list(out.schema.values()), expected)
        self.assertEqual(out["whole"].to_list(), [1, 2, None, None])
        self.assertEqual(out["flag"].to_list(), [True, False, True, None])
        only = run_tool(AutoField, {"fields": ["whole"]}, **{"in": raw})["out"]
        self.assertEqual((only.schema["whole"], only.schema["decimal"]), (pl.Int64, pl.String))
        with self.assertRaises(EngineError) as caught:
            run_tool(AutoField, {"fields": ["number"]}, **{"in": raw})
        self.assertEqual(caught.exception.code, "not_text_field")

    def test_find_replace(self) -> None:
        text = pl.DataFrame({"s": ["Apple pie", "apple", "Pear $"], "n": [1, 2, 3], "r": [{"k": 1}, {"k": 2}, {"k": 3}]})
        part = run_tool(FindReplace, {"find": "apple", "replace": "$x", "match_case": False}, **{"in": text})["out"]
        self.assertEqual(part["s"].to_list(), ["$x pie", "$x", "Pear $"])
        exact = run_tool(FindReplace, {"find": "Pear $", "replace": "P"}, **{"in": text})["out"]
        self.assertEqual(exact["s"].to_list(), ["Apple pie", "apple", "P"])
        whole = run_tool(FindReplace, {"find": "APPLE", "replace": "A", "mode": WHOLE, "match_case": False}, **{"in": text})["out"]
        self.assertEqual(whole["s"].to_list(), ["Apple pie", "A", "Pear $"])
        pattern = run_tool(FindReplace, {"find": r"(\w+) (\w+)", "replace": "$2-$1", "mode": PATTERN}, **{"in": text})["out"]
        self.assertEqual(pattern["s"].to_list(), ["pie-Apple", "apple", "Pear $"])
        for config, code in (
            ({"find": "(", "mode": PATTERN}, "bad_pattern"),
            ({"find": "a", "fields": ["r"]}, "nested_field"),
            ({"find": ""}, "missing_setting"),
        ):
            with self.assertRaises(EngineError) as caught:
                run_tool(FindReplace, config, **{"in": text})
            self.assertEqual(caught.exception.code, code)

    def test_find_replace_any_type(self) -> None:
        mixed = pl.DataFrame(
            {
                "n": [1, 22, None],
                "f": [1.5, 2.5, 1.5],
                "d": [date(2024, 1, 2), date(2024, 1, 3), None],
                "t": [datetime(2024, 1, 2, 3, 4, 5), None, datetime(2024, 1, 3)],
                "b": [True, False, None],
            }
        )
        whole = run_tool(FindReplace, {"fields": ["n", "f"], "find": "22", "replace": "5", "mode": WHOLE}, **{"in": mixed})["out"]
        self.assertEqual((whole.schema["n"], whole["n"].to_list()), (pl.Int64, [1, 5, None]))
        self.assertEqual((whole.schema["f"], whole["f"].to_list()), (pl.Float64, [1.5, 2.5, 1.5]))
        decimal = run_tool(FindReplace, {"fields": ["f"], "find": "1.5", "replace": "9", "mode": WHOLE}, **{"in": mixed})["out"]
        self.assertEqual((decimal.schema["f"], decimal["f"].to_list()), (pl.Float64, [9.0, 2.5, 9.0]))
        lost = run_tool(FindReplace, {"fields": ["n"], "find": "1", "replace": "abc", "mode": WHOLE}, **{"in": mixed})["out"]
        self.assertEqual((lost.schema["n"], lost["n"].to_list()), (pl.Int64, [None, 22, None]))
        dates = run_tool(FindReplace, {"fields": ["d"], "find": "2024-01-02", "replace": "2025-05-05", "mode": WHOLE}, **{"in": mixed})["out"]
        self.assertEqual((dates.schema["d"], dates["d"].to_list()), (pl.Date, [date(2025, 5, 5), date(2024, 1, 3), None]))
        stamps = run_tool(FindReplace, {"fields": ["t"], "find": "2024-01-03 00:00:00.000000", "replace": "2030-01-01 00:00:00", "mode": WHOLE}, **{"in": mixed})["out"]
        self.assertEqual(stamps.schema["t"], pl.Datetime("us"))
        self.assertEqual(stamps["t"].to_list(), [datetime(2024, 1, 2, 3, 4, 5), None, datetime(2030, 1, 1)])
        flags = run_tool(FindReplace, {"fields": ["b"], "find": "true", "replace": "false", "mode": WHOLE, "match_case": False}, **{"in": mixed})["out"]
        self.assertEqual((flags.schema["b"], flags["b"].to_list()), (pl.Boolean, [False, False, None]))
        part = run_tool(FindReplace, {"fields": ["n", "d"], "find": "2", "replace": "X"}, **{"in": mixed})["out"]
        self.assertEqual((part.schema["n"], part["n"].to_list()), (pl.String, ["1", "XX", None]))
        self.assertEqual(part["d"].to_list(), ["X0X4-01-0X", "X0X4-01-03", None])
        pattern = run_tool(FindReplace, {"fields": ["n"], "find": r"^(\d)(\d)$", "replace": "$2$1", "mode": PATTERN}, **{"in": mixed})["out"]
        self.assertEqual(pattern["n"].to_list(), ["1", "22", None])
        untouched = run_tool(FindReplace, {"find": "1", "replace": "x"}, **{"in": mixed})["out"]
        self.assertEqual(untouched["n"].to_list(), mixed["n"].to_list())

    def test_text_to_columns(self) -> None:
        tags = pl.DataFrame({"id": [1, 2, 3], "tags": ["a, b, c", "d", None]})
        kept = run_tool(TextToColumns, {"field": "tags", "count": 2}, **{"in": tags})["out"]
        self.assertEqual(kept.columns, ["id", "tags", "tags_1", "tags_2"])
        self.assertEqual(kept["tags_2"].to_list(), ["b, c", None, None])
        dropped = run_tool(TextToColumns, {"field": "tags", "count": 2, "rest": DROP_REST, "keep": False}, **{"in": tags})["out"]
        self.assertEqual(dropped.columns, ["id", "tags_1", "tags_2"])
        self.assertEqual(dropped["tags_2"].to_list(), ["b", None, None])
        rows = run_tool(TextToColumns, {"field": "tags", "mode": ROWS}, **{"in": tags})["out"]
        self.assertEqual(rows["tags"].to_list(), ["a", "b", "c", "d", None])
        self.assertEqual(rows["id"].to_list(), [1, 1, 1, 2, 3])
        numbers = pl.DataFrame({"n": [12.5, 3.25, None], "d": [date(2024, 1, 2), None, date(2025, 3, 4)]})
        split = run_tool(TextToColumns, {"field": "n", "delimiter": "."}, **{"in": numbers})["out"]
        self.assertEqual(split.columns, ["n", "n_1", "n_2", "d"])
        self.assertEqual(split["n"].to_list(), [12.5, 3.25, None])
        self.assertEqual((split["n_1"].to_list(), split["n_2"].to_list()), (["12", "3", None], ["5", "25", None]))
        parts = run_tool(TextToColumns, {"field": "d", "delimiter": "-", "count": 3, "keep": False}, **{"in": numbers})["out"]
        self.assertEqual(parts["d_3"].to_list(), ["02", None, "04"])
        down = run_tool(TextToColumns, {"field": "d", "delimiter": "-", "mode": ROWS}, **{"in": numbers})["out"]
        self.assertEqual((down.schema["d"], down["d"].to_list()[:4]), (pl.String, ["2024", "01", "02", None]))
        nested = pl.DataFrame({"r": [{"k": 1}], "l": [[1, 2]]})
        for name in ("r", "l"):
            with self.assertRaises(EngineError) as caught:
                run_tool(TextToColumns, {"field": name}, **{"in": nested})
            self.assertEqual(caught.exception.code, "nested_field")

    def test_running_total(self) -> None:
        values = pl.DataFrame({"g": ["x", "y", "x", "y"], "v": [1, 2, 3, None]})
        out = run_tool(RunningTotal, {"fields": ["v"]}, **{"in": values})["out"]
        self.assertEqual(out["RunTot_v"].to_list(), [1, 3, 6, None])
        grouped = run_tool(RunningTotal, {"fields": ["v"], "group_by": ["g"], "prefix": "Total "}, **{"in": values})["out"]
        self.assertEqual(grouped["Total v"].to_list(), [1, 2, 4, None])
        with self.assertRaises(EngineError) as caught:
            run_tool(RunningTotal, {"fields": ["g"]}, **{"in": values})
        self.assertEqual(caught.exception.code, "not_number_field")

    def test_multi_field_formula(self) -> None:
        numbers = pl.DataFrame({"a": [1, 2], "b": [3.0, 4.0], "c": ["x", "y"]})
        replaced = run_tool(MultiFieldFormula, {"fields": ["a", "b"], "expression": "[_CurrentField_] * 10"}, **{"in": numbers})["out"]
        self.assertEqual((replaced["a"].to_list(), replaced["b"].to_list()), ([10, 20], [30.0, 40.0]))
        config = {"fields": ["a", "b"], "expression": "[_CurrentField_] + [a]", "output": ADD, "type": "String"}
        added = run_tool(MultiFieldFormula, config, **{"in": numbers})["out"]
        self.assertEqual(added.columns, ["a", "b", "c", "a_new", "b_new"])
        self.assertEqual(added["b_new"].to_list(), ["4.0", "6.0"])
        odd = pl.DataFrame({"a]b": [1, 2], "c": [3, 4]})
        bracket = run_tool(MultiFieldFormula, {"fields": ["a]b", "c"], "expression": "[_CurrentField_] * 2"}, **{"in": odd})["out"]
        self.assertEqual((bracket["a]b"].to_list(), bracket["c"].to_list()), ([2, 4], [6, 8]))
        with self.assertRaises(EngineError) as caught:
            run_tool(MultiFieldFormula, {"fields": ["a"], "expression": "[_CurrentField_] + [ghost]"}, **{"in": numbers})
        self.assertEqual(caught.exception.code, "formula_unknown_field")

    def test_json_parse(self) -> None:
        raw = pl.DataFrame({"id": [1, 2, 3], "j": ['{"a":1,"tags":["x","y"],"o":{"k":true}}', "", '{"a":2,"tags":[]}']})
        out = run_tool(JsonParse, {"field": "j"}, **{"in": raw})["out"]
        self.assertEqual(out.columns, ["id", "j.a", "j.tags", "j.o"])
        self.assertEqual(out["j.a"].to_list(), [1, None, 2])
        self.assertEqual(out.schema["j.tags"], pl.List(pl.String))
        plain = run_tool(JsonParse, {"field": "j", "prefix": False}, **{"in": raw})["out"]
        self.assertEqual(plain.columns, ["id", "a", "tags", "o"])
        nested = run_tool(JsonParse, {"field": "j", "mode": NESTED}, **{"in": raw})["out"]
        self.assertIsInstance(nested.schema["j"], pl.Struct)
        with self.assertRaises(EngineError) as caught:
            run_tool(JsonParse, {"field": "j"}, **{"in": pl.DataFrame({"j": ["{broken"]})})
        self.assertEqual(caught.exception.code, "bad_json")
        with self.assertRaises(EngineError) as caught:
            run_tool(JsonParse, {"field": "id"}, **{"in": raw})
        self.assertEqual(caught.exception.code, "not_text_field")

    def test_unnest_and_explode(self) -> None:
        raw = pl.DataFrame({"id": [1, 2, 3], "j": ['{"a":1,"tags":["x","y"],"o":{"k":true}}', "", '{"a":2,"tags":[]}']})
        nested = run_tool(JsonParse, {"field": "j", "mode": NESTED}, **{"in": raw})["out"]
        flat = run_tool(Unnest, {}, **{"in": nested})["out"]
        self.assertEqual(flat.columns, ["id", "j.a", "j.tags", "j.o"])
        deeper = run_tool(Unnest, {}, **{"in": flat})["out"]
        self.assertEqual(deeper.columns, ["id", "j.a", "j.tags", "j.o.k"])
        with self.assertRaises(EngineError) as caught:
            run_tool(Unnest, {"fields": ["id"]}, **{"in": nested})
        self.assertEqual(caught.exception.code, "not_struct_field")
        rows = run_tool(Explode, {"fields": ["j.tags"], "position": "pos"}, **{"in": flat})["out"]
        self.assertEqual(rows.select("id", "j.tags", "pos").rows(), [(1, "x", 1), (1, "y", 2), (2, None, None), (3, None, None)])
        dropped = run_tool(Explode, {"fields": ["j.tags"], "keep_empty": False}, **{"in": flat})["out"]
        self.assertEqual(dropped["j.tags"].to_list(), ["x", "y"])
        with self.assertRaises(EngineError) as caught:
            run_tool(Explode, {"fields": ["id"]}, **{"in": flat})
        self.assertEqual(caught.exception.code, "not_list_field")

    def test_unnest_keys(self) -> None:
        records = pl.DataFrame({"id": [1, 2], "c": [{"a": 1, "b": "x", "z": 0}, {"a": 2, "b": "y", "z": 0}], "d": [{"a": 9}, {"a": 8}]})
        picked = run_tool(Unnest, {"fields": ["c"], "keys": "b\n a \n\n"}, **{"in": records})["out"]
        self.assertEqual(picked.columns, ["id", "c.b", "c.a", "d"])
        self.assertEqual(picked["c.b"].to_list(), ["x", "y"])
        plain = run_tool(Unnest, {"fields": ["c"], "keys": "a", "prefix": False, "separator": "_"}, **{"in": records})["out"]
        self.assertEqual(plain.columns, ["id", "a", "d"])
        every = run_tool(Unnest, {"keys": "a"}, **{"in": records})["out"]
        self.assertEqual(every.columns, ["id", "c.a", "d.a"])
        with self.assertRaises(EngineError) as caught:
            run_tool(Unnest, {"fields": ["c"], "keys": "a\nghost"}, **{"in": records})
        self.assertEqual((caught.exception.code, caught.exception.detail), ("missing_key", {"field": "c", "key": "ghost"}))

    def test_input_json_array_and_lines(self) -> None:
        rows = [{"id": index, "a": {"x": index}} for index in range(300)]
        rows.append({"id": 999, "late": "yes", "tags": ["t"], "a": {"x": 1, "y": 2}})
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base / "rows.json").write_text(json.dumps(rows), encoding="utf-8")
            (base / "rows.ndjson").write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
            (base / "one.json").write_text(json.dumps({"id": 1, "n": {"k": [1, 2]}}), encoding="utf-8")
            for name in ("rows.json", "rows.ndjson"):
                frame = InputData.build(InputData.configure({"path": name}), None, Context(base))["out"].collect()
                self.assertEqual(sorted(frame.columns), ["a", "id", "late", "tags"])
                self.assertEqual(frame.height, 301)
                self.assertEqual(frame.schema["a"], pl.Struct({"x": pl.Int64, "y": pl.Int64}))
                self.assertEqual(frame["late"].to_list()[-1], "yes")
            single = InputData.build(InputData.configure({"path": "one.json"}), None, Context(base))["out"].collect()
            self.assertEqual((single.height, single.schema["n"]), (1, pl.Struct({"k": pl.List(pl.Int64)})))

    def test_json_build(self) -> None:
        values = pl.DataFrame({"id": [1, 2], "name": ["a", None]})
        out = run_tool(JsonBuild, {}, **{"in": values})["out"]
        self.assertEqual(out["JSON"].to_list(), ['{"id":1,"name":"a"}', '{"id":2,"name":null}'])
        dropped = run_tool(JsonBuild, {"fields": ["name"], "output": "doc", "drop": True}, **{"in": values})["out"]
        self.assertEqual(dropped.columns, ["id", "doc"])

    def test_fill(self) -> None:
        values = pl.DataFrame({"g": ["a", "a", "b", "b"], "v": [1, None, None, 4], "s": ["x", "", None, "y"]})
        down = run_tool(Fill, {"fields": ["v", "s"]}, **{"in": values})["out"]
        self.assertEqual((down["v"].to_list(), down["s"].to_list()), ([1, 1, 1, 4], ["x", "x", "x", "y"]))
        grouped = run_tool(Fill, {"fields": ["v"], "group_by": ["g"]}, **{"in": values})["out"]
        self.assertEqual(grouped["v"].to_list(), [1, 1, None, 4])
        up = run_tool(Fill, {"fields": ["v"], "direction": UP}, **{"in": values})["out"]
        self.assertEqual(up["v"].to_list(), [1, 4, 4, 4])
        constant = run_tool(Fill, {"fields": ["v"], "direction": VALUE, "value": "0"}, **{"in": values})["out"]
        self.assertEqual(constant["v"].to_list(), [1, 0, 0, 4])
        kept = run_tool(Fill, {"fields": ["s"], "blanks": False}, **{"in": values})["out"]
        self.assertEqual(kept["s"].to_list(), ["x", "", "", "y"])

    def test_multi_row_formula(self) -> None:
        values = pl.DataFrame({"g": ["a", "a", "b", "b"], "v": [1, 2, 3, 4]})
        change = run_tool(MultiRowFormula, {"field": "d", "expression": "[v] - [Row-1:v]"}, **{"in": values})["out"]
        self.assertEqual(change["d"].to_list(), [None, 1, 1, 1])
        config = {"field": "d", "expression": "[Row+1:v]", "group_by": ["g"], "missing": ZEROS}
        ahead = run_tool(MultiRowFormula, config, **{"in": values})["out"]
        self.assertEqual(ahead["d"].to_list(), [2, 0, 4, 0])
        with self.assertRaises(EngineError) as caught:
            run_tool(MultiRowFormula, {"field": "d", "expression": "[Row-1:ghost]"}, **{"in": values})
        self.assertEqual(caught.exception.code, "formula_unknown_field")

    def test_date_time(self) -> None:
        text = pl.DataFrame({"t": ["03/01/2024", "x"]})
        dates = run_tool(DateTime, {"field": "t", "format": "%d/%m/%Y"}, **{"in": text})["out"]
        self.assertEqual(dates.schema["t"], pl.Date)
        self.assertEqual(dates["t"].to_list()[1], None)
        detected = run_tool(DateTime, {"field": "t"}, **{"in": pl.DataFrame({"t": ["2024-01-03", None]})})["out"]
        self.assertEqual(detected.schema["t"], pl.Date)
        config = {"field": "t", "direction": TO_TEXT, "format": "%b %Y", "output": "label"}
        labels = run_tool(DateTime, config, **{"in": dates})["out"]
        self.assertEqual(labels["label"].to_list(), ["Jan 2024", None])
        with self.assertRaises(EngineError) as caught:
            run_tool(DateTime, {"field": "t", "direction": TO_TEXT}, **{"in": text})
        self.assertEqual(caught.exception.code, "not_date_field")

    def test_append_fields(self) -> None:
        target = pl.DataFrame({"a": [1, 2]})
        source = pl.DataFrame({"a": [9], "b": ["z"]})
        out = run_tool(AppendFields, {}, target=target, source=source)["out"]
        self.assertEqual(out.columns, ["a", "a_source", "b"])
        self.assertEqual(out.rows(), [(1, 9, "z"), (2, 9, "z")])

    def test_input_missing_file(self) -> None:
        with self.assertRaises(EngineError) as caught:
            InputData.build(InputData.configure({"path": "nowhere.csv"}), None, Context(Path.cwd()))
        self.assertEqual(caught.exception.code, "file_not_found")


if __name__ == "__main__":
    unittest.main()
