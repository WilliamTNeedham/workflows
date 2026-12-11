# docs/ui/expression_editor.md
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from workflow.engine.messages import EngineError
from workflow.formula.compiler import compile_expression
from workflow.formula.functions import FUNCTION_NAMES, FUNCTIONS
from workflow.formula.lexer import field_reference
from workflow.formula.rows import row_resolver

FIELD_PROMPT = "Insert field…"
FUNCTION_PROMPT = "Insert function…"


class ExpressionEditor(QWidget):
    edited = Signal(str)

    def __init__(self, columns: list[str], row_references: bool = False) -> None:
        super().__init__()
        self.columns = columns
        self.row_references = row_references
        self.text = QPlainTextEdit()
        self.text.setObjectName("code")
        self.text.setTabChangesFocus(True)
        self.text.setFixedHeight(96)
        self.text.setPlaceholderText("[Amount] > 100 AND Contains([Region], 'North')")
        self.fields = QComboBox()
        self.functions = QComboBox()
        self.functions.addItem(FUNCTION_PROMPT)
        for name in FUNCTION_NAMES:
            self.functions.addItem(name)
            self.functions.setItemData(
                self.functions.count() - 1, FUNCTIONS[name.lower()].category, Qt.ItemDataRole.ToolTipRole
            )
        self.status = QLabel()
        self.status.setWordWrap(True)
        tools = QHBoxLayout()
        tools.addWidget(self.fields, 1)
        tools.addWidget(self.functions, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.text)
        layout.addLayout(tools)
        layout.addWidget(self.status)
        self.set_columns(columns)
        self.text.textChanged.connect(self.on_changed)
        self.fields.activated.connect(self.insert_field)
        self.functions.activated.connect(self.insert_function)

    def set_columns(self, columns: list[str]) -> None:
        self.columns = columns
        self.fields.clear()
        self.fields.addItem(FIELD_PROMPT)
        self.fields.addItems(columns)

    def set_text(self, text: str) -> None:
        self.text.blockSignals(True)
        self.text.setPlainText(text)
        self.text.blockSignals(False)
        self.validate()

    def on_changed(self) -> None:
        self.validate()
        self.edited.emit(self.text.toPlainText())

    def insert_field(self, index: int) -> None:
        if index > 0:
            self.text.insertPlainText(field_reference(self.fields.itemText(index)))
            self.text.setFocus()
        self.fields.setCurrentIndex(0)

    def insert_function(self, index: int) -> None:
        if index > 0:
            self.text.insertPlainText(self.functions.itemText(index) + "(")
            self.text.setFocus()
        self.functions.setCurrentIndex(0)

    def validate(self) -> None:
        source = self.text.toPlainText()
        if not source.strip():
            self.show_status("muted", "")
            return
        try:
            known = self.columns or None
            resolve = row_resolver(known, []) if self.row_references else None
            compile_expression(source, known, resolve)
        except EngineError as error:
            self.show_status("invalid", error.message().render())
            return
        self.show_status("valid", "Valid expression")

    def show_status(self, state: str, text: str) -> None:
        self.status.setObjectName(state)
        self.status.setText(text)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
