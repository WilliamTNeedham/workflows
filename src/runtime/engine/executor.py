# docs/engine/executor.md
import time
from dataclasses import dataclass, field

import polars as pl

from runtime.engine.cache import EMPTY, Cache, node_keys
from runtime.engine.messages import EngineError, Level, Message
from runtime.engine.tool import Context, Inputs, Registry
from runtime.engine.workflow import Workflow


@dataclass(slots=True)
class Plan:
    order: list[str]
    frames: dict[str, dict[str, pl.LazyFrame]] = field(default_factory=dict)
    sinks: dict[str, pl.LazyFrame] = field(default_factory=dict)
    configs: dict[str, dict[str, object]] = field(default_factory=dict)
    failed: set[str] = field(default_factory=set)
    messages: list[Message] = field(default_factory=list)
    keys: dict[str, str] = field(default_factory=dict)
    reused: set[str] = field(default_factory=set)


PREVIEW_ROWS = 500
DISTINCT_LIMIT = 1000


@dataclass(slots=True)
class Preview:
    node: str
    frames: dict[str, pl.DataFrame] = field(default_factory=dict)
    messages: list[Message] = field(default_factory=list)
    limit: int = PREVIEW_ROWS

    def error(self) -> Message | None:
        own = [m for m in self.messages if m.level is Level.ERROR and m.node == self.node]
        if own:
            return own[0]
        return next((m for m in self.messages if m.level is not Level.INFO), None)


@dataclass(slots=True)
class RunResult:
    frames: dict[str, dict[str, pl.DataFrame]] = field(default_factory=dict)
    messages: list[Message] = field(default_factory=list)
    seconds: float = 0.0
    reused: set[str] = field(default_factory=set)
    cache: Cache = EMPTY

    @property
    def ok(self) -> bool:
        return not any(message.level is Level.ERROR for message in self.messages)

    def failed_nodes(self) -> set[str]:
        return {m.node for m in self.messages if m.level is Level.ERROR and m.node is not None}


def failure(node_id: str | None, error: Exception) -> Message:
    if isinstance(error, EngineError):
        return error.message(Level.ERROR, node_id)
    return Message(Level.ERROR, "engine_error", node_id, {"kind": type(error).__name__, "text": str(error)})


def plan(
    workflow: Workflow,
    registry: Registry,
    context: Context,
    scope: set[str] | None = None,
    cache: Cache = EMPTY,
) -> Plan:
    try:
        order = workflow.order()
    except EngineError as error:
        return Plan([], failed=set(workflow.nodes), messages=[error.message()])
    if scope is not None:
        order = [node_id for node_id in order if node_id in scope]
    built = Plan(order, keys=node_keys(workflow, registry, context))
    for node_id in order:
        build_node(workflow, registry, context, node_id, built, cache)
    return built


def build_node(
    workflow: Workflow, registry: Registry, context: Context, node_id: str, built: Plan, cache: Cache
) -> None:
    node = workflow.nodes[node_id]
    tool = registry.get(node.tool)
    if tool is None:
        built.failed.add(node_id)
        built.messages.append(Message(Level.ERROR, "unknown_tool", node_id, {"tool": node.tool}))
        return
    incoming = workflow.incoming(node_id)
    if any(c.source in built.failed for c in incoming):
        built.failed.add(node_id)
        built.messages.append(Message(Level.WARNING, "skipped", node_id))
        return
    gathered: dict[str, list[pl.LazyFrame]] = {}
    for c in incoming:
        frame = built.frames.get(c.source, {}).get(c.source_port)
        if frame is not None:
            gathered.setdefault(c.target_port, []).append(frame)
    missing = next((port for port in tool.inputs if not port.optional and port.name not in gathered), None)
    if missing is not None:
        built.failed.add(node_id)
        built.messages.append(Message(Level.ERROR, "input_not_connected", node_id, {"port": missing.label}))
        return
    config = tool.configure(node.config)
    hit = cache.get(built.keys.get(node_id))
    try:
        if hit is not None and all(port.name in hit for port in tool.outputs):
            outputs = {port.name: hit[port.name].lazy() for port in tool.outputs}
            built.reused.add(node_id)
        else:
            outputs = tool.build(config, Inputs(gathered), context)
        for frame in outputs.values():
            frame.collect_schema()
    except Exception as error:
        built.failed.add(node_id)
        built.messages.append(failure(node_id, error))
        return
    built.frames[node_id] = outputs
    built.configs[node_id] = config
    if tool.sink_port is not None:
        built.sinks[node_id] = gathered[tool.sink_port][0]


def run(
    workflow: Workflow,
    registry: Registry,
    context: Context,
    scope: set[str] | None = None,
    cache: Cache = EMPTY,
) -> RunResult:
    started = time.perf_counter()
    built = plan(workflow, registry, context, scope, cache)
    keys: list[tuple[str, str]] = []
    lazies: list[pl.LazyFrame] = []
    for node_id in built.order:
        for port, frame in built.frames.get(node_id, {}).items():
            keys.append((node_id, port))
            lazies.append(frame)
        sink = built.sinks.get(node_id)
        if sink is not None:
            keys.append((node_id, registry[workflow.nodes[node_id].tool].sink_port))
            lazies.append(sink)
    result = RunResult(messages=built.messages, reused=built.reused)
    result.frames = collect(workflow, keys, lazies, result.messages)
    for node_id, lazy in built.sinks.items():
        tool = registry[workflow.nodes[node_id].tool]
        frame = result.frames.get(node_id, {}).get(tool.sink_port)
        if frame is None:
            continue
        try:
            detail = tool.sink(built.configs[node_id], frame, context)
        except Exception as error:
            result.messages.append(failure(node_id, error))
            continue
        result.messages.append(Message(Level.INFO, "written", node_id, detail))
    result.cache = cache.updated(set(built.keys.values()), fresh_entries(workflow, registry, built, result))
    result.seconds = time.perf_counter() - started
    detail: dict[str, object] = {"nodes": len(built.order), "seconds": round(result.seconds, 2)}
    if built.reused:
        detail["reused"] = len(built.reused)
    code = "run_complete_reused" if built.reused else "run_complete"
    result.messages.append(Message(Level.INFO, code, None, detail))
    return result


def fresh_entries(
    workflow: Workflow, registry: Registry, built: Plan, result: RunResult
) -> dict[str, dict[str, pl.DataFrame]]:
    entries: dict[str, dict[str, pl.DataFrame]] = {}
    failed = result.failed_nodes()
    for node_id, frames in result.frames.items():
        key = built.keys.get(node_id)
        if key is None or node_id in failed:
            continue
        outputs = registry[workflow.nodes[node_id].tool].outputs
        if outputs and all(port.name in frames for port in outputs):
            entries[key] = {port.name: frames[port.name] for port in outputs}
    return entries


def collect(
    workflow: Workflow, keys: list[tuple[str, str]], lazies: list[pl.LazyFrame], messages: list[Message]
) -> dict[str, dict[str, pl.DataFrame]]:
    try:
        frames = pl.collect_all(lazies)
    except Exception:
        return collect_each(workflow, keys, lazies, messages)
    collected: dict[str, dict[str, pl.DataFrame]] = {}
    for (node_id, port), frame in zip(keys, frames):
        collected.setdefault(node_id, {})[port] = frame
    return collected


def collect_each(
    workflow: Workflow, keys: list[tuple[str, str]], lazies: list[pl.LazyFrame], messages: list[Message]
) -> dict[str, dict[str, pl.DataFrame]]:
    collected: dict[str, dict[str, pl.DataFrame]] = {}
    broken: set[str] = set()
    for (node_id, port), lazy in zip(keys, lazies):
        if node_id in broken:
            continue
        try:
            frame = lazy.collect()
        except Exception as error:
            messages.append(failure(node_id, error))
            collected.pop(node_id, None)
            broken.add(node_id)
            for later in workflow.downstream(node_id) - broken:
                broken.add(later)
                messages.append(Message(Level.WARNING, "skipped", later))
            continue
        collected.setdefault(node_id, {})[port] = frame
    return collected


def input_schemas(
    workflow: Workflow, registry: Registry, context: Context, node_id: str, cache: Cache = EMPTY
) -> dict[str, list[pl.Schema]]:
    built = plan(workflow, registry, context, workflow.upstream(node_id), cache)
    schemas: dict[str, list[pl.Schema]] = {}
    for c in workflow.incoming(node_id):
        frame = built.frames.get(c.source, {}).get(c.source_port)
        if frame is None:
            continue
        try:
            schemas.setdefault(c.target_port, []).append(frame.collect_schema())
        except Exception:
            continue
    return schemas


def preview(
    workflow: Workflow,
    registry: Registry,
    context: Context,
    node_id: str,
    limit: int = PREVIEW_ROWS,
    cache: Cache = EMPTY,
) -> Preview:
    built = plan(workflow, registry, context, workflow.upstream(node_id) | {node_id}, cache)
    result = Preview(node_id, messages=built.messages, limit=limit)
    if node_id in built.failed:
        return result
    lazies = dict(built.frames.get(node_id, {}))
    tool = registry[workflow.nodes[node_id].tool]
    sink = built.sinks.get(node_id)
    if sink is not None and tool.sink_port is not None:
        lazies[tool.sink_port] = sink
    try:
        frames = pl.collect_all([frame.head(limit) for frame in lazies.values()])
    except Exception as error:
        result.messages.append(failure(node_id, error))
        return result
    result.frames = dict(zip(lazies, frames))
    return result


def distinct_values(
    workflow: Workflow,
    registry: Registry,
    context: Context,
    node_id: str,
    port: str,
    column: str,
    limit: int = DISTINCT_LIMIT,
    cache: Cache = EMPTY,
) -> tuple[list[object], bool]:
    built = plan(workflow, registry, context, workflow.upstream(node_id) | {node_id}, cache)
    frame = built.frames.get(node_id, {}).get(port)
    if frame is None:
        return [], False
    values = (
        frame.select(pl.col(column).unique().sort(nulls_last=False).head(limit + 1))
        .collect()
        .to_series()
        .to_list()
    )
    return values[:limit], len(values) > limit
