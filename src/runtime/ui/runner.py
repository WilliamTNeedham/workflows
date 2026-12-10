# docs/ui/runner.md
from PySide6.QtCore import QObject, QRunnable, Signal

from runtime.engine.cache import Cache
from runtime.engine.executor import Preview, RunResult, failure, preview, run
from runtime.engine.tool import Context
from runtime.engine.workflow import Workflow
from runtime.tools import REGISTRY


class RunSignals(QObject):
    finished = Signal(object)


class RunJob(QRunnable):
    def __init__(self, workflow: Workflow, context: Context, scope: set[str] | None, cache: Cache) -> None:
        super().__init__()
        self.workflow = workflow
        self.context = context
        self.scope = scope
        self.cache = cache
        self.signals = RunSignals()

    def run(self) -> None:
        try:
            result = run(self.workflow, REGISTRY, self.context, self.scope, self.cache)
        except Exception as error:
            result = RunResult(messages=[failure(None, error)], cache=self.cache)
        self.signals.finished.emit(result)


class PreviewSignals(QObject):
    finished = Signal(int, object)


class PreviewJob(QRunnable):
    def __init__(self, ticket: int, workflow: Workflow, context: Context, node_id: str, cache: Cache) -> None:
        super().__init__()
        self.ticket = ticket
        self.workflow = workflow
        self.context = context
        self.node_id = node_id
        self.cache = cache
        self.signals = PreviewSignals()

    def run(self) -> None:
        try:
            result = preview(self.workflow, REGISTRY, self.context, self.node_id, cache=self.cache)
        except Exception as error:
            result = Preview(self.node_id, messages=[failure(self.node_id, error)])
        self.signals.finished.emit(self.ticket, result)
