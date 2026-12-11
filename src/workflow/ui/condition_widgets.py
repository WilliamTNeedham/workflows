# docs/ui/condition_widgets.md
from collections.abc import Callable

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from workflow.tools.conditions import BY_KEY, Arity, Family, Operator, default_operator, operators_for
from workflow.ui.popup import place_popup
from workflow.ui.value_list import ValueList, display

Loader = Callable[[], tuple[list[object], bool]]

PLACEHOLDERS: dict[Family, str] = {
    Family.TEXT: "Enter text",
    Family.NUMBER: "Enter a number",
    Family.DATE: "YYYY-MM-DD",
    Family.BOOLEAN: "true or false",
    Family.OTHER: "Enter a value",
}
NO_OPERATOR = ""
SUMMARY_LIMIT = 3


def choosable(kind: Family, lists: bool) -> list[Operator]:
    return [op for op in operators_for(kind) if lists or op.arity is not Arity.LIST]


def summary(values: list[str | None]) -> str:
    if not values:
        return "Choose values…"
    shown = ", ".join(display(value) for value in values[:SUMMARY_LIMIT])
    extra = len(values) - SUMMARY_LIMIT
    return shown + (" +" + str(extra) if extra > 0 else "")


class ValuePopup(QFrame):
    def __init__(self, parent: QWidget, values: list[object], truncated: bool, chosen: list[str | None], done: Callable[[list[str | None]], None]) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("popup")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.done = done
        self.values = ValueList()
        self.values.set_values(values, set(chosen), truncated)
        ok = QPushButton("OK")
        ok.setObjectName("primary")
        cancel = QPushButton("Cancel")
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(ok)
        buttons.addWidget(cancel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self.values)
        layout.addLayout(buttons)
        self.resize(280, 340)

    def accept(self) -> None:
        self.done(self.values.checked())
        self.close()


class ValueRow(QWidget):
    changed = Signal()

    def __init__(
        self,
        row: dict[str, object],
        kind: Family,
        loader: Loader | None,
        suggestions: list[str] | None = None,
        optional: bool = False,
        lists: bool = True,
    ) -> None:
        super().__init__()
        self.row = row
        self.kind = kind
        self.loader = loader
        self.suggestions = suggestions or []
        self.optional = optional
        self.operator = QComboBox()
        self.operator.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        if optional:
            self.operator.addItem("", NO_OPERATOR)
        for op in choosable(kind, lists):
            self.operator.addItem(op.label_for(kind), op.key)
        current = str(row.get("operator", NO_OPERATOR if optional else default_operator(kind)))
        position = self.operator.findData(current)
        if position < 0:
            position = 0
        self.operator.setCurrentIndex(position)
        row["operator"] = self.operator.currentData()
        self.values = QHBoxLayout()
        self.values.setContentsMargins(0, 0, 0, 0)
        self.values.setSpacing(6)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.operator)
        layout.addLayout(self.values)
        self.operator.currentIndexChanged.connect(self.on_operator)
        self.fill_values()

    def selected(self) -> Operator | None:
        return BY_KEY.get(self.operator.currentData() or "")

    def on_operator(self) -> None:
        self.row["operator"] = self.operator.currentData()
        self.fill_values()
        self.changed.emit()

    def clear_values(self) -> None:
        while self.values.count():
            item = self.values.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def fill_values(self) -> None:
        self.clear_values()
        op = self.selected()
        if op is None or op.arity is Arity.NONE:
            return
        if op.arity is Arity.LIST:
            button = QPushButton(summary(list(self.row.get("values") or [])))
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.setStyleSheet("text-align: left;")
            button.clicked.connect(lambda: self.pick_values(button))
            self.values.addWidget(button)
            return
        hint = PLACEHOLDERS[op.value_family or self.kind]
        if op.key == "in_last_days":
            hint = "Number of days"
        self.values.addWidget(self.editor("value", hint))
        if op.arity is Arity.TWO:
            self.values.addWidget(QLabel("and"))
            self.values.addWidget(self.editor("value2", hint))

    def editor(self, key: str, hint: str) -> QComboBox:
        combo = QComboBox()
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        combo.addItems(self.suggestions)
        combo.setCurrentText(str(self.row.get(key) or ""))
        combo.lineEdit().setCursorPosition(0)
        combo.lineEdit().setPlaceholderText(hint)
        combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        combo.currentTextChanged.connect(lambda text: self.store(key, text))
        return combo

    def store(self, key: str, value: object) -> None:
        self.row[key] = value
        self.changed.emit()

    def pick_values(self, button: QPushButton) -> None:
        if self.loader is None:
            return
        values, truncated = self.loader()

        def done(chosen: list[str | None]) -> None:
            self.row["values"] = chosen
            button.setText(summary(chosen))
            self.changed.emit()

        popup = ValuePopup(self, values, truncated, list(self.row.get("values") or []), done)
        place_popup(popup, button.mapToGlobal(QPoint(0, button.height() + 2)), button.height() + 4)
        popup.show()
