# docs/webui/dialogs.md
from enum import StrEnum

from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from workflow.webui.protocol import APP_NAME


class Choice(StrEnum):
    SAVE = "save"
    DISCARD = "discard"
    CANCEL = "cancel"


class Dialogs:
    def open_file(self, title: str, file_filter: str, start: str) -> str | None:
        raise NotImplementedError

    def save_file(self, title: str, file_filter: str, start: str) -> str | None:
        raise NotImplementedError

    def ask_save(self, name: str) -> Choice:
        raise NotImplementedError


class NativeDialogs(Dialogs):
    def __init__(self, parent: QWidget | None = None) -> None:
        self.parent = parent

    def open_file(self, title: str, file_filter: str, start: str) -> str | None:
        chosen, _ = QFileDialog.getOpenFileName(self.parent, title, start, file_filter)
        return chosen or None

    def save_file(self, title: str, file_filter: str, start: str) -> str | None:
        chosen, _ = QFileDialog.getSaveFileName(self.parent, title, start, file_filter)
        return chosen or None

    def ask_save(self, name: str) -> Choice:
        answer = QMessageBox.question(
            self.parent,
            APP_NAME,
            "Save changes to " + name + "?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
        )
        if answer == QMessageBox.StandardButton.Save:
            return Choice.SAVE
        return Choice.DISCARD if answer == QMessageBox.StandardButton.Discard else Choice.CANCEL
