# docs/spark/notebook.md
import copy
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import polars as pl

from workflow.engine.cache import EMPTY, Cache
from workflow.engine.executor import plan
from workflow.engine.messages import EngineError, Level, Message
from workflow.engine.tool import Config, Context, Registry, Tool
from workflow.engine.workflow import Node, Workflow
from workflow.spark.code import Code, Part, Statement, identifier, py
from workflow.tools import formats

ASSETS: Path = Path(__file__).resolve().parent.parent / "assets" / "spark"
TEMPLATE: dict[str, object] = json.loads((ASSETS / "notebook.json").read_text(encoding="utf-8"))
HELPERS: dict[str, str] = {
    block.split("(", 1)[0].removeprefix("def "): block.strip()
    for block in (ASSETS / "single_file.py").read_text(encoding="utf-8").split("\n", 1)[1].split("\n\n\n")
}
HELPER_NAMES: frozenset[str] = frozenset(HELPERS) | {"unquote", "shutil", "os"}
LOGGER: str = (ASSETS / "logger.py").read_text(encoding="utf-8").split("\n", 1)[1].strip()
LOGGER_NAMES: frozenset[str] = frozenset(
    {"log", "WorkflowLog", "atexit", "logging", "signal", "struct", "sys", "threading", "time", "traceback", "uuid", "warnings"}
    | {"datetime", "timezone", "DataFrame", "Observation", "pyodbc", "get_ipython"}
)
LOG_PARAMETERS: tuple[tuple[str, str], ...] = (("log_sql_server", ""), ("log_sql_database", ""), ("log_sql_schema", "dbo"))
RESERVED: frozenset[str] = frozenset(
    {"spark", "F", "T", "Window", "json", "math", "re", "pd", "requests", "display", "notebookutils", "mssparkutils", "lambda"}
    | HELPER_NAMES
    | LOGGER_NAMES
)
SOURCES: frozenset[str] = frozenset({"input", "text_input", "api_input"})
LAKEHOUSE_FILES = "Files/"


@dataclass(slots=True)
class Parameters:
    values: list[tuple[str, object]] = field(default_factory=list)
    taken: set[str] = field(default_factory=set)

    def add(self, name: str, value: object) -> str:
        chosen = identifier(name, self.taken, "path").upper()
        self.values.append((chosen, value))
        return chosen


@dataclass(slots=True)
class Shared:
    parameters: Parameters = field(default_factory=Parameters)
    imports: set[str] = field(default_factory=set)
    helpers: set[str] = field(default_factory=set)
    taken: set[str] = field(default_factory=lambda: set(RESERVED))
    uses: dict[str, int] = field(default_factory=dict)
    producers: dict[str, tuple[str, Statement]] = field(default_factory=dict)


@dataclass(slots=True)
class Step:
    node: Node
    tool: type[Tool]
    config: Config
    inputs: dict[str, list[str]]
    schemas: dict[str, list[pl.Schema]]
    sources: dict[str, list[pl.LazyFrame]]
    outputs: dict[str, str]
    output_schemas: dict[str, pl.Schema]
    results: dict[str, pl.LazyFrame]
    code: Code
    shared: Shared
    base: Path
    name: str

    def frame(self, port: str) -> str:
        return self.frames(port)[0]

    def frames(self, port: str) -> list[str]:
        found = self.inputs.get(port) or []
        if not found:
            raise EngineError("input_not_connected", port=port)
        for name in found:
            self.shared.uses[name] = self.shared.uses.get(name, 0) + 1
        return found

    def schema(self, port: str) -> pl.Schema:
        return self.schema_list(port)[0]

    def schema_list(self, port: str) -> list[pl.Schema]:
        found = self.schemas.get(port) or []
        if not found:
            raise EngineError("input_not_connected", port=port)
        return found

    def has(self, port: str) -> bool:
        return bool(self.inputs.get(port))

    def wants(self, port: str) -> bool:
        return port in self.outputs

    def out(self, port: str) -> str:
        return self.outputs[port]

    def out_schema(self, port: str) -> pl.Schema:
        return self.output_schemas[port]

    def set(self, port: str, value: Part) -> None:
        target = self.outputs[port]
        made = self.code.assign(target, value)
        self.shared.producers[target] = (self.tool.key, made)

    def local(self, word: str) -> str:
        return identifier(self.name + "_" + word, self.shared.taken, "value")

    def function(self, verb: str) -> str:
        return identifier(verb + "_" + self.name, self.shared.taken, verb)

    def need(self, line: str) -> None:
        self.shared.imports.add(line)

    def helper(self, names: tuple[str, ...], imports: tuple[str, ...]) -> None:
        self.shared.helpers.update(names)
        self.shared.imports.update(imports)

    def path(self, key: str, text: str) -> str:
        return self.shared.parameters.add(self.name + "_" + key, lakehouse_path(text, self.base))

    def parameter(self, key: str, value: object) -> str:
        return self.shared.parameters.add(self.name + "_" + key, value)

    def require(self, key: str) -> str:
        return self.tool.require(self.config, key)


Emit = Callable[[Step], None]


@dataclass(slots=True)
class Exported:
    notebook: dict[str, object] | None
    messages: list[Message]


def lakehouse_path(text: str, base: Path) -> str:
    text = text.strip()
    if formats.is_web(text):
        return text
    candidate = Path(text)
    if candidate.is_absolute():
        try:
            relative = candidate.relative_to(base)
        except ValueError:
            relative = Path(candidate.name)
    else:
        relative = candidate
    return LAKEHOUSE_FILES + PurePosixPath(*relative.parts).as_posix()


def cell(kind: str, text: str, tags: list[str] | None = None) -> dict[str, object]:
    made = copy.deepcopy(TEMPLATE[kind])
    lines = text.split("\n")
    made["source"] = [line + "\n" for line in lines[:-1]] + [lines[-1]]
    if tags:
        made["metadata"]["tags"] = tags
    return made


def heading(text: str, level: int) -> dict[str, object]:
    return cell("markdown", "#" * level + " " + text)


def wanted_ports(workflow: Workflow, node_id: str, tool: type[Tool]) -> list[str]:
    used = {connection.source_port for connection in workflow.outgoing(node_id)}
    ports = [port.name for port in tool.outputs if port.name in used]
    if not ports and tool.outputs:
        ports = [tool.outputs[0].name]
    return ports


def export(workflow: Workflow, registry: Registry, context: Context, emitters: dict[str, Emit], cache: Cache = EMPTY) -> Exported:
    built = plan(workflow, registry, context, cache=cache)
    errors = [message for message in built.messages if message.level is Level.ERROR]
    if errors:
        return Exported(None, errors)
    shared = Shared()
    logging = [shared.parameters.add(name, value) for name, value in LOG_PARAMETERS]
    names: dict[str, dict[str, str]] = {}
    messages: list[Message] = []
    cells: list[tuple[Node, type[Tool], Code]] = []
    for node_id in built.order:
        node = workflow.nodes[node_id]
        tool = registry[node.tool]
        title = node.note or tool.label
        base = identifier(title, set(), tool.key)
        ports = wanted_ports(workflow, node_id, tool)
        names[node_id] = {
            port: identifier(base if len(ports) == 1 else base + "_" + port, shared.taken, tool.key) for port in ports
        }
        inputs: dict[str, list[str]] = {}
        schemas: dict[str, list[pl.Schema]] = {}
        sources: dict[str, list[pl.LazyFrame]] = {}
        for connection in workflow.incoming(node_id):
            inputs.setdefault(connection.target_port, []).append(names[connection.source][connection.source_port])
            frame = built.frames[connection.source][connection.source_port]
            schemas.setdefault(connection.target_port, []).append(frame.collect_schema())
            sources.setdefault(connection.target_port, []).append(frame)
        outputs = built.frames.get(node_id, {})
        code = Code()
        step = Step(
            node,
            tool,
            built.configs[node_id],
            inputs,
            schemas,
            sources,
            names[node_id],
            {port: outputs[port].collect_schema() for port in ports if port in outputs},
            outputs,
            code,
            shared,
            context.base_dir,
            identifier(title, set(), tool.key),
        )
        try:
            emitters[tool.key](step)
        except EngineError as error:
            messages.append(error.message(Level.ERROR, node_id))
            continue
        cells.append((node, tool, code))
    if messages:
        return Exported(None, messages)
    for target, (key, statement) in shared.producers.items():
        statement.cache = key not in SOURCES and shared.uses.get(target, 0) > 1
    return Exported(notebook(workflow.name, shared, cells, logging), [])


def notebook(title: str, shared: Shared, steps: list[tuple[Node, type[Tool], Code]], logging: list[str]) -> dict[str, object]:
    made = copy.deepcopy(TEMPLATE["notebook"])
    cells: list[dict[str, object]] = [heading(title, 1)]
    setup = "\n".join(name + " = " + py(value) for name, value in shared.parameters.values)
    cells.append(cell("code", setup, ["parameters"]))
    imports = sorted(shared.imports, key=lambda line: (line.startswith("from"), line)) + list(TEMPLATE["imports"])
    cells.append(cell("code", "\n".join(imports)))
    if shared.helpers:
        cells.append(heading("Helpers", 2))
        cells.append(cell("code", "\n\n\n".join(text for name, text in HELPERS.items() if name in shared.helpers)))
    cells.append(heading("Logging", 2))
    cells.append(cell("code", LOGGER + "\n\n\nlog = WorkflowLog(" + ", ".join([py(title), *logging]) + ")"))
    for node, tool, code in steps:
        cells.append(heading(node.note + " (" + tool.label + ")" if node.note else tool.label, 2))
        started = "log.step(" + ", ".join(py(part) for part in (node.note or tool.label, tool.label, node.id)) + ")"
        cells.append(cell("code", started + "\n" + code.text()))
    cells.append(heading("Finish", 2))
    cells.append(cell("code", "log.finish()"))
    made["cells"] = cells
    return made
