# docs/webui/bridge.md
import json
import sys
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QByteArray, QMimeData, QObject, QSettings, QThreadPool, Signal, Slot
from PySide6.QtGui import QGuiApplication

from workflow import __version__
import polars as pl

from workflow.engine.cache import EMPTY, Cache
from workflow.engine.datatypes import TYPES
from workflow.engine.executor import DISTINCT_LIMIT, PREVIEW_ROWS, RunResult, failure
from workflow.engine.messages import EngineError, Level
from workflow.engine.tool import Context
from workflow.engine.workflow import Workflow, is_fragment
from workflow.formula.compiler import compile_expression
from workflow.formula.rows import row_resolver
from workflow.logging.logger import SILENT, Logger
from workflow.logging.records import Level as LogLevel
from workflow.spark.emitters import EMITTERS
from workflow.spark.notebook import export
from workflow.tools import REGISTRY
from workflow.tools.conditions import condition
from workflow.webui.console import LogRelay
from workflow.webui.dialogs import Choice, Dialogs
from workflow.webui.frames import PAGE_LIMIT, frame_json
from workflow.webui.jobs import Job, Outcome, Work, distinct_work, preview_work, run_work, schemas_work, state_work
from workflow.webui.preferences import Preferences
from workflow.webui.protocol import (
    APP_NAME,
    CLIPBOARD_MIME,
    PROTOCOL,
    NOTEBOOK_FILTER,
    WORKFLOW_FILTER,
    Payload,
    Request,
    decode,
    encode,
    failed,
    ok,
    problem,
)
from workflow.webui.registry_json import registry_json

WORKFLOW_SUFFIX = ".flow"
NOTEBOOK_SUFFIX = ".ipynb"
Action = Callable[[Request], Payload]


@dataclass(slots=True)
class DocumentState:
    name: str = "Untitled"
    path: str | None = None
    dirty: bool = False


def nothing(*arguments: object) -> None:
    return None


def workflow_from(request: Request) -> Workflow:
    data = request.data.get("workflow")
    if not isinstance(data, dict):
        raise EngineError("bad_request", text="workflow is required")
    try:
        return Workflow.from_dict(data)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise EngineError("bad_request", text="the workflow is malformed: " + str(error)) from error


def context_for(path: str | None) -> Context:
    return Context(Path(path).resolve().parent if path else Path.cwd())


def shown_path(chosen: Path, base: Path) -> str:
    resolved = chosen.resolve()
    if resolved.is_relative_to(base):
        return resolved.relative_to(base).as_posix()
    return str(resolved)


class Bridge(QObject):
    job_finished = Signal(str)
    close_requested = Signal()
    log_record = Signal(str)

    def __init__(
        self,
        settings: QSettings,
        dialogs: Dialogs,
        startup: Path | None = None,
        pool: QThreadPool | None = None,
        on_document: Callable[[str, bool], None] = nothing,
        on_close: Callable[[], None] = nothing,
        dev: bool = False,
        log: Logger = SILENT,
        relay: LogRelay | None = None,
    ) -> None:
        super().__init__()
        self.log = log
        self.relay = relay if relay is not None else LogRelay()
        self.relay.record.connect(self.log_record)
        self.preferences = Preferences(settings)
        self.dialogs = dialogs
        self.startup = startup
        self.pool = pool if pool is not None else QThreadPool.globalInstance()
        self.on_document = on_document
        self.on_close = on_close
        self.dev = dev
        self.document = DocumentState()
        self.cache: Cache = EMPTY
        self.result: RunResult | None = None
        self.running = False
        self.ticket = 0
        self.jobs: dict[int, Job] = {}

    def handle(self, text: str, action: Action) -> str:
        try:
            return encode(action(decode(text)))
        except EngineError as error:
            level = Level.WARNING if error.code == "bad_fragment" else Level.ERROR
            self.log.log(LogLevel.DEBUG, error.code, error.message().render(), detail={"action": action.__qualname__})
            return encode(failed(error.message(level)))
        except Exception as error:
            self.log.exception(error, "request_crashed", detail={"action": action.__qualname__})
            return encode(failed(failure(None, error)))

    @Slot(result=str)
    def log_history(self) -> str:
        return self.handle("", lambda request: ok(records=list(self.relay.history)))

    def start_folder(self, current: str | None) -> str:
        if current:
            return str(Path(current).resolve().parent)
        return self.preferences.folder() or str(Path.cwd())

    @Slot(result=str)
    def hello(self) -> str:
        return self.handle(
            "",
            lambda request: ok(
                protocol=PROTOCOL,
                app=APP_NAME,
                version=__version__,
                startup_path=str(self.startup) if self.startup is not None else None,
                dev=self.dev,
                platform=sys.platform,
            ),
        )

    @Slot(result=str)
    def registry(self) -> str:
        return self.handle("", lambda request: ok(**registry_json()))

    @Slot(result=str)
    def load_preferences(self) -> str:
        return self.handle("", lambda request: ok(**self.preferences.read()))

    @Slot(str, result=str)
    def save_preferences(self, text: str) -> str:
        def action(request: Request) -> Payload:
            self.preferences.write(request.text("theme"), request.data.get("layout"), "layout" in request.data)
            return ok()

        return self.handle(text, action)

    @Slot(result=str)
    def new_workflow(self) -> str:
        return self.handle("", lambda request: ok(path=None, name="Untitled", workflow=Workflow().to_dict()))

    @Slot(str, result=str)
    def open_workflow(self, text: str) -> str:
        return self.handle(text, self.do_open)

    def do_open(self, request: Request) -> Payload:
        path = request.text("path")
        if path is None:
            path = self.dialogs.open_file("Open workflow", WORKFLOW_FILTER, self.start_folder(request.text("current")))
            if path is None:
                return ok(cancelled=True)
        target = Path(path).resolve()
        workflow = Workflow.load(target)
        self.log.log(LogLevel.INFO, "opened", str(target), workflow=workflow.name)
        self.preferences.remember_folder(str(target.parent))
        return ok(cancelled=False, path=str(target), name=target.stem, workflow=workflow.to_dict())

    @Slot(str, result=str)
    def save_workflow(self, text: str) -> str:
        return self.handle(text, lambda request: self.do_save(request, False))

    @Slot(str, result=str)
    def save_workflow_as(self, text: str) -> str:
        return self.handle(text, lambda request: self.do_save(request, True))

    def do_save(self, request: Request, choose: bool) -> Payload:
        workflow = workflow_from(request)
        path = request.text("path")
        if path is None or choose:
            start = path or str(Path(self.start_folder(None)) / (workflow.name + WORKFLOW_SUFFIX))
            path = self.dialogs.save_file("Save workflow", WORKFLOW_FILTER, start)
            if path is None:
                return ok(cancelled=True)
        target = Path(path)
        if not target.suffix:
            target = target.with_suffix(WORKFLOW_SUFFIX)
        target = target.resolve()
        workflow.name = target.stem
        try:
            workflow.save(target)
        except OSError as error:
            raise EngineError("file_write_failed", path=target, text=str(error)) from error
        self.log.log(LogLevel.INFO, "saved", str(target), workflow=workflow.name)
        self.preferences.remember_folder(str(target.parent))
        return ok(cancelled=False, path=str(target), name=target.stem)

    @Slot(str, result=str)
    def export_fabric(self, text: str) -> str:
        return self.handle(text, self.do_export)

    def do_export(self, request: Request) -> Payload:
        workflow = workflow_from(request)
        current = request.text("path")
        exported = export(workflow, REGISTRY, context_for(current), EMITTERS)
        if exported.notebook is None:
            for message in exported.messages:
                self.log.log(LogLevel.WARNING, "export_" + message.code, message.render(), workflow=workflow.name, node=message.node or "", detail=dict(message.detail))
            return failed(*exported.messages)
        folder = Path(current).resolve().parent if current else Path(self.start_folder(None))
        chosen = self.dialogs.save_file("Export as Fabric notebook", NOTEBOOK_FILTER, str(folder / (workflow.name + NOTEBOOK_SUFFIX)))
        if chosen is None:
            return ok(cancelled=True)
        target = Path(chosen)
        if not target.suffix:
            target = target.with_suffix(NOTEBOOK_SUFFIX)
        target = target.resolve()
        try:
            target.write_text(json.dumps(exported.notebook, indent=1, ensure_ascii=False), encoding="utf-8")
        except OSError as error:
            raise EngineError("file_write_failed", path=target, text=str(error)) from error
        self.log.log(LogLevel.INFO, "exported", str(target), workflow=workflow.name)
        return ok(cancelled=False, path=str(target))

    @Slot(str, result=str)
    def ask_save_changes(self, text: str) -> str:
        def action(request: Request) -> Payload:
            choice: Choice = self.dialogs.ask_save(request.text("name", self.document.name) or self.document.name)
            return ok(choice=choice.value)

        return self.handle(text, action)

    @Slot(str, result=str)
    def set_document_state(self, text: str) -> str:
        def action(request: Request) -> Payload:
            self.document = DocumentState(request.text("name", "Untitled") or "Untitled", request.text("path"), request.flag("dirty"))
            self.on_document(self.document.name, self.document.dirty)
            return ok()

        return self.handle(text, action)

    @Slot(result=str)
    def close_window(self) -> str:
        def action(request: Request) -> Payload:
            self.document.dirty = False
            self.on_close()
            return ok()

        return self.handle("", action)

    @Slot(str, result=str)
    def pick_file(self, text: str) -> str:
        return self.handle(text, self.do_pick)

    def do_pick(self, request: Request) -> Payload:
        base = context_for(request.text("path")).base_dir.resolve()
        current = request.text("current")
        start = str(base / current) if current else str(base)
        title = request.text("title", "Choose a file") or "Choose a file"
        file_filter = request.text("filter", "") or ""
        if request.text("kind", "open") == "save":
            chosen = self.dialogs.save_file(title, file_filter, start)
        else:
            chosen = self.dialogs.open_file(title, file_filter, start)
        if chosen is None:
            return ok(cancelled=True)
        return ok(cancelled=False, path=shown_path(Path(chosen), base))

    @Slot(str, result=str)
    def validate_expression(self, text: str) -> str:
        return self.handle(text, self.do_validate)

    def do_validate(self, request: Request) -> Payload:
        source = request.text("expression", "") or ""
        if not source.strip():
            return ok(valid=True, empty=True, problem=None)
        known = request.list_of_text("columns") or None
        try:
            resolve = row_resolver(known, []) if request.flag("row_references") else None
            compile_expression(source, known, resolve)
        except EngineError as error:
            return ok(valid=False, empty=False, problem=problem(error.message()))
        return ok(valid=True, empty=False, problem=None)

    @Slot(str, result=str)
    def validate_conditions(self, text: str) -> str:
        return self.handle(text, self.do_check_conditions)

    def do_check_conditions(self, request: Request) -> Payload:
        field = request.text("field", "") or ""
        dtype = TYPES.get(request.text("type", "") or "", pl.Binary())
        rows = request.data.get("conditions")
        schema = pl.Schema({field: dtype})
        try:
            for row in rows if isinstance(rows, list) else []:
                if isinstance(row, dict):
                    condition(row, schema)
        except EngineError as error:
            return ok(valid=False, problem=problem(error.message()))
        return ok(valid=True, problem=None)

    @Slot(str, result=str)
    def fragment_extract(self, text: str) -> str:
        def action(request: Request) -> Payload:
            ids = request.list_of_text("ids") or []
            return ok(fragment=workflow_from(request).extract(set(ids)))

        return self.handle(text, action)

    @Slot(str, result=str)
    def fragment_insert(self, text: str) -> str:
        def action(request: Request) -> Payload:
            workflow = workflow_from(request)
            fragment = request.data.get("fragment")
            ids = workflow.insert(fragment if isinstance(fragment, dict) else {}, request.number("dx", 0), request.number("dy", 0))
            return ok(workflow=workflow.to_dict(), ids=ids)

        return self.handle(text, action)

    @Slot(str, result=str)
    def clipboard_write(self, text: str) -> str:
        def action(request: Request) -> Payload:
            fragment = request.data.get("fragment")
            if not is_fragment(fragment):
                raise EngineError("bad_fragment")
            body = json.dumps(fragment, indent=2)
            mime = QMimeData()
            mime.setData(CLIPBOARD_MIME, QByteArray(body.encode("utf-8")))
            mime.setText(body)
            QGuiApplication.clipboard().setMimeData(mime)
            return ok()

        return self.handle(text, action)

    @Slot(result=str)
    def clipboard_read(self) -> str:
        def action(request: Request) -> Payload:
            mime = QGuiApplication.clipboard().mimeData()
            if mime is None:
                raise EngineError("bad_fragment")
            raw = bytes(mime.data(CLIPBOARD_MIME)).decode("utf-8") if mime.hasFormat(CLIPBOARD_MIME) else mime.text()
            try:
                fragment = json.loads(raw)
            except ValueError:
                fragment = None
            if not is_fragment(fragment):
                raise EngineError("bad_fragment")
            return ok(fragment=fragment)

        return self.handle("", action)

    def launch(self, kind: str, work: Work) -> Payload:
        self.ticket += 1
        job = Job(self.ticket, kind, work, self.log)
        job.setAutoDelete(False)
        job.signals.finished.connect(self.on_finished)
        self.jobs[self.ticket] = job
        self.pool.start(job)
        return ok(ticket=self.ticket)

    @Slot(object)
    def on_finished(self, outcome: Outcome) -> None:
        self.jobs.pop(outcome.ticket, None)
        if outcome.kind == "run":
            self.running = False
            if outcome.run is not None:
                self.result = outcome.run
                self.cache = outcome.run.cache
        payload: Payload = {"ticket": outcome.ticket, "kind": outcome.kind, **outcome.payload}
        self.job_finished.emit(encode(payload))

    def target(self, request: Request, workflow: Workflow) -> str:
        node = request.required("node")
        if node not in workflow.nodes:
            raise EngineError("unknown_node", node=node)
        return node

    @Slot(str, result=str)
    def start_preview(self, text: str) -> str:
        def action(request: Request) -> Payload:
            workflow = workflow_from(request)
            node = self.target(request, workflow)
            limit = request.number("limit", PREVIEW_ROWS)
            return self.launch("preview", preview_work(workflow, context_for(request.text("path")), node, limit, self.cache))

        return self.handle(text, action)

    @Slot(str, result=str)
    def start_input_schemas(self, text: str) -> str:
        def action(request: Request) -> Payload:
            workflow = workflow_from(request)
            node = self.target(request, workflow)
            return self.launch("input_schemas", schemas_work(workflow, context_for(request.text("path")), node, self.cache))

        return self.handle(text, action)

    @Slot(str, result=str)
    def start_tool_state(self, text: str) -> str:
        def action(request: Request) -> Payload:
            key = request.required("tool")
            tool = REGISTRY.get(key)
            if tool is None:
                raise EngineError("unknown_tool", tool=key)
            config = request.data.get("config")
            work = state_work(tool, config if isinstance(config, dict) else {}, context_for(request.text("path")))
            return self.launch("tool_state", work)

        return self.handle(text, action)

    @Slot(str, result=str)
    def start_distinct_values(self, text: str) -> str:
        def action(request: Request) -> Payload:
            workflow = workflow_from(request)
            node = self.target(request, workflow)
            work = distinct_work(
                workflow,
                context_for(request.text("path")),
                node,
                request.required("port"),
                request.required("column"),
                request.number("limit", DISTINCT_LIMIT),
                self.cache,
            )
            return self.launch("distinct_values", work)

        return self.handle(text, action)

    @Slot(str, result=str)
    def start_run(self, text: str) -> str:
        def action(request: Request) -> Payload:
            if self.running:
                raise EngineError("run_busy")
            workflow = workflow_from(request)
            scope = request.text("scope")
            if scope is not None and scope not in workflow.nodes:
                raise EngineError("unknown_node", node=scope)
            self.running = True
            log = self.log.bind(uuid.uuid4().hex, workflow.name)
            return self.launch("run", run_work(workflow, context_for(request.text("path")), scope, self.cache, log))

        return self.handle(text, action)

    @Slot(str, result=str)
    def result_rows(self, text: str) -> str:
        def action(request: Request) -> Payload:
            node = request.required("node")
            port = request.required("port")
            frame = self.result.frames.get(node, {}).get(port) if self.result is not None else None
            if frame is None:
                raise EngineError("no_result", node=node, port=port)
            limit = min(request.number("limit", PAGE_LIMIT), PAGE_LIMIT)
            return ok(node=node, port=port, frame=frame_json(frame, max(request.number("offset", 0), 0), limit))

        return self.handle(text, action)

    @Slot(result=str)
    def clear_cache(self) -> str:
        def action(request: Request) -> Payload:
            self.cache = EMPTY
            self.result = None
            return ok(cache_entries=0)

        return self.handle("", action)
