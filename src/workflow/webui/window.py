# docs/webui/window.md
import os
from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QSettings, QUrl
from PySide6.QtGui import QCloseEvent, QColor, QGuiApplication
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow

from workflow.webui import scheme
from workflow.logging.logger import SILENT, Logger
from workflow.webui.bridge import Bridge
from workflow.webui.console import LoggedPage, LogRelay
from workflow.webui.dialogs import Dialogs, NativeDialogs
from workflow.webui.protocol import APP_NAME

DEV_VARIABLE = "WORKFLOW_WEB_DEV"
CHANNEL_SCRIPT = ":/qtwebchannel/qwebchannel.js"
CHANNEL_NAME = "workflow"
MISSING_PAGE: Path = Path(__file__).resolve().parent / "missing.html"
GEOMETRY_KEY = "geometry"
SETTINGS_FILE = "WebDesigner"
BACKGROUNDS: dict[str, str] = {"light": "#F3F4F6", "dark": "#141414"}
START_SIZE = (1500, 920)


def channel_source() -> str:
    file = QFile(CHANNEL_SCRIPT)
    file.open(QIODevice.OpenModeFlag.ReadOnly)
    return bytes(file.readAll()).decode("utf-8")


class WebWindow(QMainWindow):
    def __init__(
        self,
        startup: Path | None = None,
        settings: QSettings | None = None,
        dialogs: Dialogs | None = None,
        dev_url: str | None = None,
        log: Logger = SILENT,
        relay: LogRelay | None = None,
    ) -> None:
        super().__init__()
        self.settings = settings if settings is not None else QSettings(APP_NAME, SETTINGS_FILE)
        self.closing = False
        self.dev_url = dev_url if dev_url is not None else os.environ.get(DEV_VARIABLE)
        self.bridge = Bridge(
            self.settings,
            dialogs if dialogs is not None else NativeDialogs(self),
            startup,
            on_document=self.show_title,
            on_close=self.finish,
            dev=bool(self.dev_url),
            log=log,
            relay=relay,
        )
        self.view = QWebEngineView(self)
        self.page = LoggedPage(self.view.page().profile(), log, self.view)
        self.view.setPage(self.page)
        self.page.setBackgroundColor(QColor(BACKGROUNDS[self.bridge.preferences.theme()]))
        self.install_channel()
        self.setCentralWidget(self.view)
        self.show_title("Untitled", False)
        geometry = self.settings.value(GEOMETRY_KEY)
        if geometry is None or not self.restoreGeometry(geometry):
            self.resize(*START_SIZE)
        self.load()

    def install_channel(self) -> None:
        script = QWebEngineScript()
        script.setName("qwebchannel")
        script.setSourceCode(channel_source())
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        script.setRunsOnSubFrames(False)
        self.page.scripts().insert(script)
        self.channel = QWebChannel(self.page)
        self.channel.registerObject(CHANNEL_NAME, self.bridge)
        self.page.setWebChannel(self.channel, QWebEngineScript.ScriptWorldId.MainWorld)

    def load(self) -> None:
        if self.dev_url:
            self.view.setUrl(QUrl(self.dev_url))
        elif scheme.built():
            self.handler = scheme.StaticHandler()
            self.page.profile().installUrlSchemeHandler(scheme.SCHEME.encode("ascii"), self.handler)
            self.view.setUrl(scheme.home())
        else:
            body = MISSING_PAGE.read_text(encoding="utf-8").replace("{{folder}}", str(scheme.STATIC))
            self.view.setHtml(body)

    def show_title(self, name: str, dirty: bool) -> None:
        self.setWindowTitle(("● " if dirty else "") + name + " — " + APP_NAME)

    def finish(self) -> None:
        self.closing = True
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.bridge.document.dirty and not self.closing:
            event.ignore()
            self.bridge.close_requested.emit()
            return
        self.settings.setValue(GEOMETRY_KEY, self.saveGeometry())
        event.accept()
