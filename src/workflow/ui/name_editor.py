# docs/ui/name_editor.md
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLineEdit, QWidget


class NameEditor(QLineEdit):
    committed = Signal(str)

    def __init__(self, parent: QWidget, text: str) -> None:
        super().__init__(text, parent)
        self.finished = False
        self.editingFinished.connect(self.commit)

    def open(self) -> None:
        self.selectAll()
        self.show()
        self.setFocus(Qt.FocusReason.MouseFocusReason)

    def commit(self) -> None:
        if self.finished:
            return
        self.finished = True
        self.committed.emit(self.text().strip())
        self.hide()
        self.deleteLater()

    def cancel(self) -> None:
        if self.finished:
            return
        self.finished = True
        self.hide()
        self.deleteLater()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.cancel()
            return
        super().keyPressEvent(event)
