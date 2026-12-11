# docs/tests.md
import tempfile
import unittest
from pathlib import Path

import polars as pl

from workflow.engine.cache import EMPTY, node_keys
from workflow.engine.executor import distinct_values, input_schemas, preview, run
from workflow.engine.messages import EngineError, Level
from workflow.engine.tool import Context
from workflow.engine.workflow import Connection, Workflow
from workflow.tools import REGISTRY

DATA = "name,group,score\nann,a,1\nbo,b,2\ncy,a,3\ndi,b,x"


def pipeline() -> tuple[Workflow, dict[str, str]]:
    workflow = Workflow("test")
    source = workflow.add("text_input", config={"data": DATA})
    keep = workflow.add("filter", config={"expression": "[group] = 'a'"})
    total = workflow.add("summarize", config={"fields": [{"field": "score", "action": "Count"}]})
    sink = workflow.add("output", config={"path": "out/result.csv"})
    workflow.connect(Connection(source.id, "out", keep.id, "in"), True)
    workflow.connect(Connection(keep.id, "true", total.id, "in"), True)
    workflow.connect(Connection(total.id, "out", sink.id, "in"), True)
    return workflow, {"source": source.id, "keep": keep.id, "total": total.id, "sink": sink.id}


class WorkflowTests(unittest.TestCase):
    def test_order_and_cycles(self) -> None:
        workflow, ids = pipeline()
        self.assertEqual(workflow.order(), [ids["source"], ids["keep"], ids["total"], ids["sink"]])
        with self.assertRaises(EngineError) as caught:
            workflow.connect(Connection(ids["total"], "out", ids["keep"], "in"), True)
        self.assertEqual(caught.exception.code, "cycle")

    def test_exclusive_input_replaces(self) -> None:
        workflow, ids = pipeline()
        extra = workflow.add("text_input")
        workflow.connect(Connection(extra.id, "out", ids["keep"], "in"), True)
        self.assertEqual([c.source for c in workflow.incoming(ids["keep"])], [extra.id])

    def test_remove_drops_connections(self) -> None:
        workflow, ids = pipeline()
        workflow.remove(ids["keep"])
        self.assertEqual(len(workflow.connections), 1)
        self.assertEqual(workflow.next_id(), "n5")

    def test_save_and_load(self) -> None:
        workflow, _ = pipeline()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "w.flow"
            workflow.save(path)
            loaded = Workflow.load(path)
        self.assertEqual(loaded.to_dict(), workflow.to_dict())

    def test_load_rejects_other_files(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.flow"
            path.write_text("{}", encoding="utf-8")
            with self.assertRaises(EngineError):
                Workflow.load(path)


class ExecutorTests(unittest.TestCase):
    def test_run_writes_and_reports(self) -> None:
        workflow, ids = pipeline()
        with tempfile.TemporaryDirectory() as folder:
            result = run(workflow, REGISTRY, Context(Path(folder)))
            self.assertTrue(result.ok, [m.render() for m in result.messages])
            written = pl.read_csv(Path(folder) / "out" / "result.csv")
        self.assertEqual(written["Count_score"].to_list(), [2])
        self.assertEqual(result.frames[ids["keep"]]["true"].height, 2)
        self.assertEqual(result.frames[ids["keep"]]["false"].height, 2)
        self.assertEqual(result.frames[ids["sink"]]["in"].height, 1)
        self.assertTrue(any(m.code == "written" for m in result.messages))

    def test_errors_are_attributed_and_downstream_skipped(self) -> None:
        workflow, ids = pipeline()
        workflow.nodes[ids["keep"]].config["expression"] = "[nope] = 1"
        result = run(workflow, REGISTRY, Context(Path.cwd()))
        self.assertFalse(result.ok)
        self.assertEqual(result.failed_nodes(), {ids["keep"]})
        skipped = {m.node for m in result.messages if m.code == "skipped"}
        self.assertEqual(skipped, {ids["total"], ids["sink"]})
        self.assertIn(ids["source"], result.frames)

    def test_runtime_failure_falls_back_to_per_node(self) -> None:
        workflow = Workflow()
        source = workflow.add("text_input", config={"data": "v\n1\n2"})
        broken = workflow.add("formula", config={"formulas": [{"field": "d", "expression": "Pow([v], 'x')"}]})
        workflow.connect(Connection(source.id, "out", broken.id, "in"), True)
        result = run(workflow, REGISTRY, Context(Path.cwd()))
        self.assertIn(broken.id, result.failed_nodes())
        self.assertIn(source.id, result.frames)

    def test_unconnected_input(self) -> None:
        workflow = Workflow()
        node = workflow.add("filter", config={"expression": "true"})
        result = run(workflow, REGISTRY, Context(Path.cwd()))
        self.assertEqual([m.code for m in result.messages if m.level is Level.ERROR], ["input_not_connected"])
        self.assertEqual(result.failed_nodes(), {node.id})

    def test_preview_limits_rows_and_reports_errors(self) -> None:
        workflow, ids = pipeline()
        shown = preview(workflow, REGISTRY, Context(Path.cwd()), ids["keep"], limit=1)
        self.assertEqual(set(shown.frames), {"true", "false"})
        self.assertEqual(shown.frames["true"].height, 1)
        self.assertIsNone(shown.error())
        sink = preview(workflow, REGISTRY, Context(Path.cwd()), ids["sink"])
        self.assertEqual(sink.frames["in"].height, 1)
        workflow.nodes[ids["keep"]].config["expression"] = "[nope]"
        broken = preview(workflow, REGISTRY, Context(Path.cwd()), ids["total"])
        self.assertEqual(broken.frames, {})
        self.assertEqual((broken.error().code, broken.error().node), ("formula_unknown_field", ids["keep"]))

    def test_distinct_values(self) -> None:
        workflow, ids = pipeline()
        values, truncated = distinct_values(workflow, REGISTRY, Context(Path.cwd()), ids["source"], "out", "group")
        self.assertEqual((values, truncated), (["a", "b"], False))
        values, truncated = distinct_values(workflow, REGISTRY, Context(Path.cwd()), ids["source"], "out", "name", limit=2)
        self.assertEqual((len(values), truncated), (2, True))

    def test_input_schemas(self) -> None:
        workflow, ids = pipeline()
        schemas = input_schemas(workflow, REGISTRY, Context(Path.cwd()), ids["total"])
        self.assertEqual(schemas["in"][0].names(), ["name", "group", "score"])


class FragmentTests(unittest.TestCase):
    def test_extract_and_insert(self) -> None:
        workflow, ids = pipeline()
        fragment = workflow.extract({ids["keep"], ids["total"]})
        self.assertEqual(len(fragment["nodes"]), 2)
        self.assertEqual(len(fragment["connections"]), 1)
        added = workflow.insert(fragment, 10.0, 20.0)
        self.assertEqual(len(added), 2)
        first = workflow.nodes[added[0]]
        self.assertEqual((first.tool, first.y), ("filter", 20.0))
        self.assertIn(Connection(added[0], "true", added[1], "in"), workflow.connections)
        first.config["expression"] = "changed"
        self.assertEqual(workflow.nodes[ids["keep"]].config["expression"], "[group] = 'a'")

    def test_insert_rejects_other_data(self) -> None:
        with self.assertRaises(EngineError) as caught:
            Workflow().insert({"format": "something else"}, 0.0, 0.0)
        self.assertEqual(caught.exception.code, "bad_fragment")


class CacheTests(unittest.TestCase):
    def test_keys_follow_config_and_upstream(self) -> None:
        workflow, ids = pipeline()
        context = Context(Path.cwd())
        before = node_keys(workflow, REGISTRY, context)
        self.assertEqual(set(before), set(ids.values()))
        workflow.nodes[ids["keep"]].x = 500.0
        self.assertEqual(node_keys(workflow, REGISTRY, context), before)
        workflow.nodes[ids["keep"]].config["expression"] = "[group] = 'b'"
        after = node_keys(workflow, REGISTRY, context)
        self.assertEqual(after[ids["source"]], before[ids["source"]])
        self.assertNotEqual(after[ids["keep"]], before[ids["keep"]])
        self.assertNotEqual(after[ids["total"]], before[ids["total"]])

    def test_second_run_reuses_unchanged_tools(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            workflow, ids = pipeline()
            context = Context(Path(folder))
            first = run(workflow, REGISTRY, context)
            self.assertEqual(first.reused, set())
            self.assertEqual(len(first.cache), 3)
            second = run(workflow, REGISTRY, context, cache=first.cache)
            self.assertEqual(second.reused, {ids["source"], ids["keep"], ids["total"]})
            self.assertEqual(second.messages[-1].code, "run_complete_reused")
            self.assertTrue(any(m.code == "written" for m in second.messages))
            workflow.nodes[ids["keep"]].config["expression"] = "[group] = 'b'"
            third = run(workflow, REGISTRY, context, cache=second.cache)
            self.assertEqual(third.reused, {ids["source"]})
            self.assertEqual(third.frames[ids["total"]]["out"].item(0, 0), 2)
            self.assertEqual(len(third.cache), 3)

    def test_input_file_change_invalidates(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "data.csv"
            data.write_text("a\n1\n2\n", encoding="utf-8")
            workflow = Workflow()
            source = workflow.add("input", config={"path": "data.csv"})
            context = Context(Path(folder))
            first = run(workflow, REGISTRY, context)
            data.write_text("a\n1\n2\n3\n", encoding="utf-8")
            second = run(workflow, REGISTRY, context, cache=first.cache)
            self.assertEqual(second.reused, set())
            self.assertEqual(second.frames[source.id]["out"].height, 3)

    def test_scoped_run_and_cached_preview(self) -> None:
        workflow, ids = pipeline()
        context = Context(Path.cwd())
        scoped = run(workflow, REGISTRY, context, scope=workflow.upstream(ids["keep"]) | {ids["keep"]})
        self.assertEqual(set(scoped.frames), {ids["source"], ids["keep"]})
        self.assertFalse(any(m.code == "written" for m in scoped.messages))
        shown = preview(workflow, REGISTRY, context, ids["total"], cache=scoped.cache)
        self.assertEqual(shown.frames["out"].item(0, 0), 2)
        self.assertIs(EMPTY.get("missing"), None)


EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
OFFLINE = ("sales_by_region", "customer_orders", "events_log")
WRITTEN = {
    "customer_orders": {
        "unmatched_orders.csv": 21,
        "revenue_vs_target.xlsx": 8,
        "revenue_country_by_segment.csv": 8,
        "top_products.csv": 10,
        "customer_summary.json": 388,
        "monthly_trend.csv": 12,
    },
    "events_log": {"errors_by_service.csv": 12, "user_activity.csv": 120, "events_by_day.csv": 9},
}


def rerouted(name: str, folder: Path) -> Workflow:
    workflow = Workflow.load(EXAMPLES / (name + ".flow"))
    for node in workflow.nodes.values():
        if node.tool == "output":
            node.config["path"] = str(folder / Path(str(node.config["path"])).name)
    return workflow


class ExampleTests(unittest.TestCase):
    def test_offline_examples_run(self) -> None:
        for name in OFFLINE:
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                result = run(rerouted(name, Path(folder)), REGISTRY, Context(EXAMPLES))
                errors = [message.render() for message in result.messages if message.level is Level.ERROR]
                self.assertEqual(errors, [])
                written = {Path(str(m.detail["path"])).name: m.detail["rows"] for m in result.messages if m.code == "written"}
                for file, rows in WRITTEN.get(name, {}).items():
                    self.assertEqual(written.get(file), rows, file)
                    self.assertTrue((Path(folder) / file).stat().st_size > 0)

    def test_every_example_is_well_formed(self) -> None:
        for path in sorted(EXAMPLES.glob("*.flow")):
            with self.subTest(path.name):
                workflow = Workflow.load(path)
                workflow.order()
                for node in workflow.nodes.values():
                    self.assertIn(node.tool, REGISTRY)
                    self.assertTrue(node.note)
                    if node.tool == "input":
                        self.assertTrue((EXAMPLES / str(node.config["path"])).is_file(), node.config["path"])
                for c in workflow.connections:
                    self.assertIsNotNone(REGISTRY[workflow.nodes[c.source].tool].output_port(c.source_port))
                    self.assertIsNotNone(REGISTRY[workflow.nodes[c.target].tool].input_port(c.target_port))


if __name__ == "__main__":
    unittest.main()
