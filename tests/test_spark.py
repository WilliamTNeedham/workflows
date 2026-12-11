# docs/tests.md
import ast
import builtins
import unittest
from pathlib import Path

from workflow.engine.executor import plan
from workflow.engine.messages import EngineError, Level
from workflow.engine.settings import Kind
from workflow.engine.tool import Context
from workflow.engine.workflow import Connection, Workflow
from workflow.formula.functions import FUNCTIONS
import polars as pl

from workflow.spark.code import Code, call, chain, identifier, method
from workflow.spark.emitters import EMITTERS
from workflow.spark.expr import col
from workflow.spark.formula import TRANSLATIONS, translate
from workflow.spark.notebook import HELPERS, LOGGER, export, lakehouse_path
from workflow.spark.patterns import java
from workflow.tools import REGISTRY

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
SCHEMA = pl.Schema({"a": pl.Int64, "b": pl.Int64, "d": pl.Date, "t": pl.String, "x y": pl.Int64})
IO_FUNCTIONS: tuple[str, ...] = ("read_", "write_", "fetch_", "interpolate_")
LOGGER_FUNCTIONS: frozenset[str] = frozenset(node.name for node in ast.walk(ast.parse(LOGGER)) if isinstance(node, ast.FunctionDef))
CONFIGS: dict[str, dict[str, object]] = {
    "api_input": {"url": "https://jsonplaceholder.typicode.com/users"},
    "input": {"path": "data/orders.csv"},
    "output": {"path": "out/result.csv", "delimiter": ";", "custom_delimiter": "~"},
    "cross_tab": {"group": ["region"], "header": "product", "value": "quantity"},
    "date_time": {"field": "order_date", "format": "%d/%m/%Y"},
    "explode": {"fields": ["words"]},
    "formula": {"formulas": [{"field": "x", "type": "", "expression": "[quantity] + 1"}]},
    "join": {"keys": [{"left": "order_id", "right": "order_id"}]},
    "json_parse": {"field": "raw", "paths": [{"path": "a.b", "name": "ab", "type": ""}]},
    "lookup": {"keys": [{"field": "region", "lookup": "region"}]},
    "multi_field_formula": {"fields": ["quantity"], "expression": "[_CurrentField_] * 2"},
    "multi_row_formula": {"field": "prev", "expression": "[Row-1:quantity]", "group_by": ["region"]},
    "running_total": {"fields": ["quantity"]},
    "sort": {"fields": [{"field": "region", "order": "Ascending", "text": "Alphabetical", "nulls": ""}]},
    "summarize": {
        "fields": [
            {"field": "region", "action": "Group By", "name": "", "option": ""},
            {"field": "quantity", "action": "Sum", "name": "", "option": ""},
        ]
    },
    "text_to_columns": {"field": "sales_rep", "delimiter": " "},
    "window": {"fields": ["quantity"]},
    "filter": {"mode": "Expression", "expression": "[quantity] > 3"},
    "find_replace": {"find": "a", "replace": "b", "lookup_find": "region", "lookup_replace": "product"},
    "sample": {"field": "quantity"},
    "record_id": {"after": "region"},
}
PREPARED: dict[str, dict[str, str]] = {
    "explode": {"field": "words", "type": "", "expression": "Split([sales_rep], ' ')"},
    "json_parse": {"field": "raw", "type": "", "expression": "'{\"a\": {\"b\": 1}}'"},
}


def source_of(notebook: dict) -> str:
    return "\n\n".join("".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code")


def undefined(source: str) -> set[str]:
    tree = ast.parse(source)
    defined = set(dir(builtins)) | {"spark", "display", "get_ipython"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            defined.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            defined.add(node.id)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            defined.add(node.name)
    return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)} - defined


def single(key: str, config: dict[str, object]) -> Workflow:
    workflow = Workflow(name="check")
    node = workflow.add(key, config=config)
    for port in REGISTRY[key].inputs:
        source = workflow.add("input", config={"path": "data/orders.csv"})
        if key in PREPARED:
            made = workflow.add("formula", config={"formulas": [PREPARED[key]]})
            workflow.connect(Connection(source.id, "out", made.id, "in"), True)
            source = made
        workflow.connect(Connection(source.id, "out", node.id, port.name), True)
    return workflow


class CoverageTests(unittest.TestCase):
    def test_every_tool_has_an_emitter(self) -> None:
        self.assertEqual(set(EMITTERS), set(REGISTRY))

    def test_every_function_has_a_translation(self) -> None:
        self.assertEqual(set(TRANSLATIONS), set(FUNCTIONS))

    def test_no_helper_library(self) -> None:
        for flow in sorted(EXAMPLES.glob("*.flow")):
            with self.subTest(flow=flow.name):
                result = export(Workflow.load(flow), REGISTRY, Context(flow.parent.resolve()), EMITTERS)
                tree = ast.parse(source_of(result.notebook))
                made = [node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
                self.assertEqual([name for name in made if not name.startswith(IO_FUNCTIONS) and name not in HELPERS and name not in LOGGER_FUNCTIONS], [])

    def test_helpers_parse(self) -> None:
        for name, text in HELPERS.items():
            with self.subTest(helper=name):
                self.assertEqual([node.name for node in ast.parse(text).body], [name])


class ExportTests(unittest.TestCase):
    def check(self, workflow: Workflow, base: Path) -> dict:
        result = export(workflow, REGISTRY, Context(base), EMITTERS)
        self.assertIsNotNone(result.notebook, [(m.code, m.detail) for m in result.messages])
        source = source_of(result.notebook)
        compile(source, workflow.name, "exec")
        self.assertEqual(undefined(source), set(), workflow.name)
        return result.notebook

    def test_examples_export(self) -> None:
        for flow in sorted(EXAMPLES.glob("*.flow")):
            with self.subTest(flow=flow.name):
                self.check(Workflow.load(flow), flow.parent.resolve())

    def test_every_tool_and_choice_exports(self) -> None:
        for key, tool in sorted(REGISTRY.items()):
            base = CONFIGS.get(key, {})
            trials = [base]
            for setting in tool.settings:
                if setting.kind == Kind.CHOICE:
                    trials.extend({**base, setting.key: choice} for choice in setting.choices)
                elif setting.kind == Kind.BOOLEAN:
                    trials.append({**base, setting.key: not setting.default})
            exported = 0
            for config in trials:
                workflow = single(key, config)
                if any(message.level is Level.ERROR for message in plan(workflow, REGISTRY, Context(EXAMPLES)).messages):
                    continue
                with self.subTest(tool=key, config=config):
                    self.check(workflow, EXAMPLES)
                    exported += 1
            self.assertGreater(exported, 0, key)

    def test_problems_name_the_node(self) -> None:
        workflow = single("formula", {})
        node = next(node for node in workflow.nodes.values() if node.tool == "formula")
        result = export(workflow, REGISTRY, Context(EXAMPLES), EMITTERS)
        self.assertIsNone(result.notebook)
        self.assertEqual([(m.code, m.node) for m in result.messages], [("missing_setting", node.id)])

    def test_every_step_is_logged(self) -> None:
        workflow = Workflow.load(EXAMPLES / "sales_by_region.flow")
        notebook = self.check(workflow, EXAMPLES)
        sources = ["".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"]
        self.assertIn('LOG_SQL_SERVER = ""', sources[0])
        self.assertIn('LOG_SQL_SCHEMA = "dbo"', sources[0])
        self.assertTrue(sources[-2 - len(workflow.nodes)].endswith('log = WorkflowLog("sales_by_region", LOG_SQL_SERVER, LOG_SQL_DATABASE, LOG_SQL_SCHEMA)'))
        steps = [source for source in sources if source.startswith("log.step(")]
        self.assertEqual(len(steps), len(workflow.nodes))
        self.assertTrue(steps[0].startswith('log.step("Orders", "Read File", "n1")\n'))
        self.assertEqual(sources[-1], "log.finish()")

    def test_spark_writes_make_single_files(self) -> None:
        notebook = self.check(single("output", {"path": "out/result.csv"}), EXAMPLES)
        source = source_of(notebook)
        self.assertIn("write_single_file(", source)
        self.assertNotIn("def write_file_per_value", source)
        split = source_of(self.check(single("output", {"path": "out/result.csv", "split_by": "region"}), EXAMPLES))
        self.assertIn('write_file_per_value(read_file, WRITE_FILE_PATH, "region", "csv"', split)
        self.assertNotIn("def write_single_file", split)

    def test_paths_become_parameters(self) -> None:
        notebook = self.check(single("output", {"path": "out/result.csv"}), EXAMPLES)
        tagged = [cell for cell in notebook["cells"] if "parameters" in cell["metadata"].get("tags", [])]
        text = "".join(tagged[0]["source"])
        self.assertIn('"Files/data/orders.csv"', text)
        self.assertIn('"Files/out/result.csv"', text)

    def test_secrets_become_parameters(self) -> None:
        notebook = self.check(single("api_input", {**CONFIGS["api_input"], "auth": "bearer", "token": "s3cret"}), EXAMPLES)
        steps = "".join(notebook["cells"][-3]["source"])
        self.assertNotIn("s3cret", steps)
        self.assertIn("WEB_API_TOKEN", steps)


class PartsTests(unittest.TestCase):
    def test_java_patterns(self) -> None:
        self.assertEqual(java("%Y-%m-%d %H:%M:%S"), "yyyy-MM-dd HH:mm:ss")
        self.assertEqual(java("%d of %B"), "dd 'of' MMMM")
        self.assertEqual(java("%.3f"), ".SSS")

    def test_lakehouse_paths(self) -> None:
        base = EXAMPLES.resolve()
        self.assertEqual(lakehouse_path("data/orders.csv", base), "Files/data/orders.csv")
        self.assertEqual(lakehouse_path(str(base / "data" / "orders.csv"), base), "Files/data/orders.csv")
        self.assertEqual(lakehouse_path(str(base.parent.parent / "elsewhere.csv"), base), "Files/elsewhere.csv")
        self.assertEqual(lakehouse_path("https://x.org/a.csv", base), "https://x.org/a.csv")

    def test_identifiers(self) -> None:
        taken: set[str] = set()
        self.assertEqual(identifier("Revenue + month", taken, "step"), "revenue_month")
        self.assertEqual(identifier("Revenue + month", taken, "step"), "revenue_month_2")
        self.assertEqual(identifier("OrderID", taken, "step"), "order_id")
        self.assertEqual(identifier("2024", taken, "step"), "step_2024")
        self.assertEqual(identifier("class", taken, "step"), "step_class")

    def test_columns_are_quoted(self) -> None:
        self.assertEqual(col("a.b`c").doc.flat(), 'F.col("`a.b``c`")')
        self.assertEqual(col("x y").doc.flat(), 'F.col("x y")')

    def test_formulas(self) -> None:
        for source, expected in [
            ("[a] + 1", 'F.col("a") + 1'),
            ("[a] % 3", 'F.pmod("a", 3)'),
            ("Round([a], 2)", 'F.bround("a", 2)'),
            ("if [a] > 1 then 'x' else 'y' endif", 'F.when(F.col("a") > 1, "x").otherwise("y")'),
            ("DateFormat([d], '%Y-%m')", 'F.date_format("d", "yyyy-MM")'),
            ("!IsNull([t])", 'F.col("t").isNotNull()'),
            ("[x y] * 2", 'F.col("x y") * 2'),
        ]:
            with self.subTest(source=source):
                self.assertEqual(translate(source, SCHEMA).doc.flat(), expected)

    def test_short_code_stays_on_one_line(self) -> None:
        code = Code()
        code.assign("kept", chain("orders", method("limit", "10")))
        self.assertEqual(code.text(), "kept = orders.limit(10)")

    def test_long_code_breaks_per_method(self) -> None:
        code = Code()
        fields = ['"field_' + str(number) + '"' for number in range(12)]
        code.assign("chosen", chain("orders", method("select", *fields), method("cache")))
        lines = code.text().split("\n")
        self.assertEqual(lines[0], "chosen = (")
        self.assertEqual(lines[1], "    orders")
        self.assertTrue(lines[2].startswith("    .select("))
        self.assertEqual(lines[-2:], ["    .cache()", ")"])
        self.assertTrue(all(len(line) <= 100 for line in lines))

    def test_long_calls_break_per_argument(self) -> None:
        code = Code()
        code.assign("value", call("F.concat_ws", *['"part_number_' + str(number) + '"' for number in range(10)]))
        lines = code.text().split("\n")
        self.assertEqual(lines[0], "value = F.concat_ws(")
        self.assertEqual(lines[1], '    "part_number_0",')
        self.assertEqual(lines[-1], ")")

    def test_formula_errors_are_data(self) -> None:
        for source, code in [
            ("Round([a], [b])", "formula_literal_required"),
            ("PadLeft([a], 'wide')", "formula_whole_number_required"),
            ("Nope([a])", "formula_unknown_function"),
            ("Upper()", "formula_argument_count"),
        ]:
            with self.subTest(source=source):
                with self.assertRaises(EngineError) as caught:
                    translate(source, SCHEMA)
                self.assertEqual(caught.exception.code, code)


if __name__ == "__main__":
    unittest.main()
