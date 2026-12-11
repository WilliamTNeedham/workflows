# docs/ui/expand_menu.md
from collections.abc import Callable

import polars as pl
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QVBoxLayout, QWidget

from workflow.ui.column_menu import ExpandRequest, ExplodeRequest, FormulaRequest
from workflow.ui.popup import place_popup
from workflow.ui.theme import Theme
from workflow.ui.transforms import LIST, TRANSFORMS, Transform, ask_argument, expression
from workflow.ui.value_list import ValueList

POPUP_WIDTH = 280
POPUP_HEIGHT = 380
POPUP_MINIMUM = 250
KEY_ROW = 26
EXPLODE_LABEL = "Expand to new rows"


def record_keys(dtype: pl.DataType) -> list[str]:
    return [field.name for field in dtype.fields] if isinstance(dtype, pl.Struct) else []


class ExpandMenu(QFrame):
    chosen = Signal(object)

    def __init__(self, parent: QWidget, theme: Theme, field: str, dtype: pl.DataType) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("popup")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.field = field
        title = QLabel(field)
        title.setObjectName("heading")
        title.setToolTip(field)
        self.keys = ValueList()
        self.keys.set_values(record_keys(dtype), None, False)
        self.prefix = QCheckBox("Use original column name as prefix")
        self.prefix.setChecked(True)
        ok = QPushButton("OK")
        ok.setObjectName("primary")
        cancel = QPushButton("Cancel")
        ok.clicked.connect(self.apply)
        cancel.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(ok)
        buttons.addWidget(cancel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.addWidget(title)
        layout.addWidget(self.keys, 1)
        layout.addWidget(self.prefix)
        layout.addLayout(buttons)
        self.resize(POPUP_WIDTH, min(POPUP_HEIGHT, POPUP_MINIMUM + KEY_ROW * len(self.keys.values)))

    def request(self) -> ExpandRequest | None:
        checked = [key for key in self.keys.checked() if key is not None]
        if not checked:
            return None
        every = not self.keys.unchecked()
        return ExpandRequest(self.field, () if every else tuple(checked), self.prefix.isChecked())

    def apply(self) -> None:
        request = self.request()
        if request is not None:
            self.chosen.emit(request)
        self.close()

    def show_at(self, point: QPoint, above: int = 0) -> None:
        place_popup(self, point, above)
        self.show()
        self.keys.search.setFocus()


def list_menu(parent: QWidget, field: str, choose: Callable[[object], None]) -> QMenu:
    menu = QMenu(parent)
    menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    menu.addAction(EXPLODE_LABEL, lambda: choose(ExplodeRequest(field)))
    for transform in TRANSFORMS[LIST]:
        menu.addAction(transform.label, lambda checked=False, chosen=transform: run_list_transform(parent, field, chosen, choose))
    return menu


def run_list_transform(parent: QWidget, field: str, transform: Transform, choose: Callable[[object], None]) -> None:
    arg = ask_argument(parent, transform)
    if arg is not None:
        choose(FormulaRequest(field, expression(transform, field, arg)))
