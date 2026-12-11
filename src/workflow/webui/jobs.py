# docs/webui/jobs.md
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QObject, QRunnable, Signal

from workflow.engine.cache import Cache
from workflow.engine.executor import RunResult, distinct_values, failure, input_schemas, preview, run
from workflow.engine.tool import Context, Tool
from workflow.engine.workflow import Workflow
from workflow.logging.logger import SILENT, Logger
from workflow.tools import REGISTRY
from workflow.webui.frames import cell, frame_json, schema_json
from workflow.webui.protocol import Payload, failed, ok, problem


@dataclass(slots=True)
class Outcome:
    ticket: int
    kind: str
    payload: Payload
    run: RunResult | None = None


class JobSignals(QObject):
    finished = Signal(object)


Work = Callable[[], tuple[Payload, RunResult | None]]


class Job(QRunnable):
    def __init__(self, ticket: int, kind: str, work: Work, log: Logger = SILENT) -> None:
        super().__init__()
        self.ticket = ticket
        self.kind = kind
        self.work = work
        self.log = log
        self.signals = JobSignals()

    def run(self) -> None:
        try:
            payload, result = self.work()
        except Exception as error:
            self.log.exception(error, "job_crashed", detail={"kind": self.kind, "ticket": self.ticket})
            payload, result = failed(failure(None, error)), None
        self.signals.finished.emit(Outcome(self.ticket, self.kind, payload, result))


def preview_work(workflow: Workflow, context: Context, node: str, limit: int, cache: Cache) -> Work:
    def work() -> tuple[Payload, RunResult | None]:
        result = preview(workflow, REGISTRY, context, node, limit, cache)
        error = result.error()
        payload = ok(
            node=node,
            limit=limit,
            full=False,
            frames={port: frame_json(frame) for port, frame in result.frames.items()},
            problem=problem(error) if error is not None else None,
            messages=[problem(message) for message in result.messages],
        )
        return payload, None

    return work


def schemas_work(workflow: Workflow, context: Context, node: str, cache: Cache) -> Work:
    def work() -> tuple[Payload, RunResult | None]:
        schemas = input_schemas(workflow, REGISTRY, context, node, cache)
        payload = ok(node=node, schemas={port: [schema_json(schema) for schema in found] for port, found in schemas.items()})
        return payload, None

    return work


def state_work(tool: type[Tool], config: dict[str, object], context: Context) -> Work:
    def work() -> tuple[Payload, RunResult | None]:
        state = tool.state(tool.configure(config), context)
        return ok(tool=tool.key, values=state.values, choices=state.choices), None

    return work


def distinct_work(
    workflow: Workflow, context: Context, node: str, port: str, column: str, limit: int, cache: Cache
) -> Work:
    def work() -> tuple[Payload, RunResult | None]:
        values, truncated = distinct_values(workflow, REGISTRY, context, node, port, column, limit, cache)
        return ok(node=node, port=port, column=column, values=[cell(value) for value in values], truncated=truncated), None

    return work


def run_summary(result: RunResult, scope: str | None) -> Payload:
    failed_nodes = result.failed_nodes()
    nodes: dict[str, Payload] = {}
    for node_id, frames in result.frames.items():
        nodes[node_id] = {
            "ports": {port: {"rows": frame.height, "columns": frame.width} for port, frame in frames.items()},
            "reused": node_id in result.reused,
            "failed": node_id in failed_nodes,
        }
    for node_id in failed_nodes - set(nodes):
        nodes[node_id] = {"ports": {}, "reused": False, "failed": True}
    return ok(
        scope=scope,
        success=result.ok,
        seconds=round(result.seconds, 3),
        nodes=nodes,
        messages=[problem(message) for message in result.messages],
        cache_entries=len(result.cache),
    )


def run_work(workflow: Workflow, context: Context, scope: str | None, cache: Cache, log: Logger = SILENT) -> Work:
    def work() -> tuple[Payload, RunResult | None]:
        nodes = workflow.upstream(scope) | {scope} if scope is not None else None
        result = run(workflow, REGISTRY, context, nodes, cache, log)
        return run_summary(result, scope), result

    return work
