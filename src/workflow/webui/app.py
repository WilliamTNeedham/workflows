# docs/webui/app.md
import atexit
import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication

from workflow.logging.hooks import catch_everything
from workflow.logging.logger import Logger
from workflow.logging.sinks import file_sink, log_folder
from workflow.webui import devserver, scheme
from workflow.webui.console import LogRelay, catch_qt
from workflow.webui.protocol import APP_NAME
from workflow.webui.registry_json import ASSETS
from workflow.webui.window import DEV_VARIABLE, WebWindow

DEBUG_VARIABLE = "QTWEBENGINE_REMOTE_DEBUGGING"
DEBUG_PORT = "9222"


def dev_url(dev: bool) -> tuple[str | None, devserver.DevServer | None]:
    given = os.environ.get(DEV_VARIABLE)
    if given:
        return given, None
    if not dev or not devserver.available():
        return None, None
    if not devserver.ensure_dependencies():
        return None, None
    server = devserver.DevServer()
    atexit.register(server.stop)
    if server.start():
        return server.url, server
    return None, None


def launch(path: Path | None = None, dev: bool = False) -> int:
    folder = log_folder()
    relay = LogRelay()
    log = Logger((file_sink(folder), relay.send))
    catch_everything(log, folder)
    catch_qt(log)
    url, server = dev_url(dev)
    if url:
        os.environ.setdefault(DEBUG_VARIABLE, DEBUG_PORT)
    elif not scheme.built():
        print("The built web designer is missing from src/workflow/webui/static; reinstall Workflow.", file=sys.stderr)
    scheme.register()
    QGuiApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(ASSETS / "icons" / "app.svg")))
    window = WebWindow(path.resolve() if path is not None else None, dev_url=url, log=log, relay=relay)
    window.show()
    try:
        return app.exec()
    finally:
        if server is not None:
            server.stop()
