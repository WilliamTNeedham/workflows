# docs/webui/console.md
import json
from collections import deque

from PySide6.QtCore import QMessageLogContext, QObject, QtMsgType, Signal, qInstallMessageHandler
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile

from workflow.logging.logger import Logger
from workflow.logging.records import Level, Record

HISTORY = 2000
QT_LEVELS: dict[QtMsgType, Level] = {
    QtMsgType.QtWarningMsg: Level.WARNING,
    QtMsgType.QtCriticalMsg: Level.ERROR,
    QtMsgType.QtFatalMsg: Level.CRITICAL,
}
PAGE_LEVELS: dict[QWebEnginePage.JavaScriptConsoleMessageLevel, Level] = {
    QWebEnginePage.JavaScriptConsoleMessageLevel.InfoMessageLevel: Level.DEBUG,
    QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel: Level.WARNING,
    QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel: Level.ERROR,
}


class LogRelay(QObject):
    record = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.history: deque[dict[str, object]] = deque(maxlen=HISTORY)

    def send(self, record: Record) -> None:
        data = record.data()
        self.history.append(data)
        self.record.emit(json.dumps(data, default=str, ensure_ascii=False))


def catch_qt(log: Logger) -> None:
    def handler(kind: QtMsgType, context: QMessageLogContext, text: str) -> None:
        level = QT_LEVELS.get(kind)
        if level is None:
            return
        detail = {"category": context.category or "", "file": context.file or "", "line": context.line}
        log.log(level, "qt_message", text, detail=detail)

    qInstallMessageHandler(handler)


class LoggedPage(QWebEnginePage):
    def __init__(self, profile: QWebEngineProfile, log: Logger, parent: QObject | None = None) -> None:
        super().__init__(profile, parent)
        self.log = log
        self.renderProcessTerminated.connect(self.on_terminated)

    def javaScriptConsoleMessage(
        self, level: QWebEnginePage.JavaScriptConsoleMessageLevel, message: str, line: int, source: str
    ) -> None:
        self.log.log(PAGE_LEVELS.get(level, Level.INFO), "page_console", message, detail={"source": source, "line": line})

    def on_terminated(self, status: QWebEnginePage.RenderProcessTerminationStatus, code: int) -> None:
        self.log.log(Level.CRITICAL, "page_crashed", "The page's render process ended.", detail={"status": status.name, "code": code})
