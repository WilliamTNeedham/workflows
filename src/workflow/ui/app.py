# docs/ui/app.md
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from workflow.ui.main_window import APP_NAME, MainWindow
from workflow.ui.theme import ASSETS, ui_font


def launch(path: Path | None = None) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setFont(ui_font())
    app.setWindowIcon(QIcon(str(ASSETS / "icons" / "app.svg")))
    window = MainWindow(path)
    window.resize(1500, 920)
    window.show()
    return app.exec()
