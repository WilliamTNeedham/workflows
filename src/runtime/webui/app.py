# docs/webui/app.md
import atexit
import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication

from runtime.webui import devserver, scheme
from runtime.webui.protocol import APP_NAME
from runtime.webui.registry_json import ASSETS
from runtime.webui.window import DEV_VARIABLE, WebWindow

DEBUG_VARIABLE = "QTWEBENGINE_REMOTE_DEBUGGING"
DEBUG_PORT = "9222"


def dev_url(use_server: bool) -> tuple[str | None, devserver.DevServer | None]:
    given = os.environ.get(DEV_VARIABLE)
    if given:
        return given, None
    if not use_server or not devserver.available():
        return None, None
    if not devserver.ensure_dependencies():
        return None, None
    server = devserver.DevServer()
    atexit.register(server.stop)
    if server.start():
        return server.url, server
    return None, None


def launch(path: Path | None = None, use_server: bool = True) -> int:
    url, server = dev_url(use_server)
    if url:
        os.environ.setdefault(DEBUG_VARIABLE, DEBUG_PORT)
    elif not scheme.built():
        print("The web designer is not built; run 'npm run build' in web/ (or install Node.js to use the dev server).", file=sys.stderr)
    scheme.register()
    QGuiApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(ASSETS / "icons" / "app.svg")))
    window = WebWindow(path.resolve() if path is not None else None, dev_url=url)
    window.show()
    try:
        return app.exec()
    finally:
        if server is not None:
            server.stop()
