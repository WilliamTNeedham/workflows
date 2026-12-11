# docs/ui/conditions_editor.md
from collections.abc import Callable

import polars as pl
from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from workflow.tools.conditions import BY_KEY, JOINS, Family, blank_condition, default_operator, family
from workflow.ui.condition_widgets import ValueRow
from workflow.ui.theme import Theme

ValuesFor = Callable[[str], tuple[list[object], bool]]
Row = dict[str, object]


class ConditionCard(QFrame):
    changed = Signal()
    removed = Signal()
    retyped = Signal()

    def __init__(self, index: int, row: Row, schema: dict[str, pl.DataType], values_for: ValuesFor, theme: Theme) -> None:
        super().__init__()
        self.setObjectName("card")
        self.row = row
        self.schema = schema
        top = QHBoxLayout()
        top.setSpacing(6)
        if index == 0:
            lead = QLabel("Where")
            lead.setObjectName("caption")
            lead.setFixedWidth(58)
            top.addWidget(lead)
        else:
            join = QComboBox()
            join.addItems(list(JOINS))
            join.setCurrentText(str(row.get("join", JOINS[0])))
            join.setFixedWidth(68)
            join.currentTextChanged.connect(self.set_join)
            top.addWidget(join)
        self.field = QComboBox()
        self.field.setEditable(not schema)
        names = list(schema)
        current = str(row.get("field", ""))
        if current and current not in names:
            names.insert(0, current)
        if not current and schema:
            self.field.addItem("Choose a field…", "")
        for name in names:
            self.field.addItem(name, name)
        self.field.setCurrentIndex(max(self.field.findData(current), 0))
        if not schema:
            self.field.setEditText(current)
        self.field.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.field.currentIndexChanged.connect(self.set_field)
        if not schema:
            self.field.editTextChanged.connect(self.set_typed_field)
        top.addWidget(self.field)
        remove = QToolButton()
        remove.setObjectName("subtle")
        remove.setIcon(theme.icon("dismiss.svg", "icon_muted"))
        remove.setIconSize(QSize(14, 14))
        remove.setToolTip("Remove condition")
        remove.clicked.connect(self.removed.emit)
        top.addWidget(remove)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 8, 10)
        layout.setSpacing(6)
        layout.addLayout(top)
        if current or not schema:
            kind = self.kind()
            if not self.fits(kind):
                row["operator"] = default_operator(kind)
            values = ValueRow(row, kind, lambda: values_for(str(row.get("field", ""))))
            values.changed.connect(self.changed.emit)
            layout.addWidget(values)

    def kind(self) -> Family:
        dtype = self.schema.get(str(self.row.get("field", "")))
        return family(dtype) if dtype is not None else Family.OTHER

    def fits(self, kind: Family) -> bool:
        operator = BY_KEY.get(str(self.row.get("operator", "")))
        return operator is not None and kind in operator.families

    def set_join(self, text: str) -> None:
        self.row["join"] = text
        self.changed.emit()

    def set_field(self) -> None:
        self.row["field"] = self.field.currentData() or ""
        self.row["values"] = []
        self.retyped.emit()

    def set_typed_field(self, text: str) -> None:
        self.row["field"] = text
        self.changed.emit()


class ConditionsEditor(QWidget):
    edited = Signal()

    def __init__(self, rows: list[Row], schema: dict[str, pl.DataType], values_for: ValuesFor, theme: Theme) -> None:
        super().__init__()
        self.rows = rows
        self.schema = schema
        self.values_for = values_for
        self.theme = theme
        self.cards = QVBoxLayout()
        self.cards.setContentsMargins(0, 0, 0, 0)
        self.cards.setSpacing(8)
        add = QPushButton(theme.icon("add.svg", "accent"), " Add condition")
        add.setObjectName("link")
        add.clicked.connect(self.add)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addLayout(self.cards)
        layout.addWidget(add)
        if not rows:
            rows.append(blank_condition())
        self.rebuild()

    def rebuild(self) -> None:
        while self.cards.count():
            widget = self.cards.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        for index, row in enumerate(self.rows):
            card = ConditionCard(index, row, self.schema, self.values_for, self.theme)
            card.changed.connect(self.edited.emit)
            card.retyped.connect(self.on_retyped)
            card.removed.connect(lambda row=row: self.remove(row))
            self.cards.addWidget(card)

    def on_retyped(self) -> None:
        self.rebuild()
        self.edited.emit()

    def add(self) -> None:
        self.rows.append(blank_condition())
        self.rebuild()
        self.edited.emit()

    def remove(self, row: Row) -> None:
        del self.rows[next(index for index, candidate in enumerate(self.rows) if candidate is row)]
        if not self.rows:
            self.rows.append(blank_condition())
        self.rebuild()
        self.edited.emit()
