# docs/ui/table_editor.md
from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from workflow.engine.settings import Kind, Setting
from workflow.ui.choice_combo import choice_combo
from workflow.ui.expression_editor import ExpressionEditor

Row = dict[str, object]
CHOICE_WEIGHT = 1.4
FLAG_WIDTH = 52


class TableEditor(QWidget):
    edited = Signal()

    def __init__(self, setting: Setting, rows: list[Row], columns_for: Callable[[str], list[str]]) -> None:
        super().__init__()
        self.setting = setting
        self.rows = rows
        self.columns_for = columns_for
        self.bound = -1
        self.table = QTableWidget(0, len(setting.columns))
        self.table.setHorizontalHeaderLabels([column.label for column in setting.columns])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.setMinimumHeight(180)
        self.table.viewport().installEventFilter(self)
        self.expression = next(
            (index for index, column in enumerate(setting.columns) if column.kind is Kind.EXPRESSION), -1
        )
        self.editor: ExpressionEditor | None = None
        buttons = QHBoxLayout()
        for text, action in (
            ("Add", self.add),
            ("Remove", self.remove),
            ("Up", lambda: self.move(-1)),
            ("Down", lambda: self.move(1)),
        ):
            button = QPushButton(text)
            button.clicked.connect(action)
            buttons.addWidget(button)
        if setting.columns and setting.columns[0].kind is Kind.COLUMN and self.expression < 0:
            every = QPushButton("Add all fields")
            every.clicked.connect(self.add_all)
            buttons.addWidget(every)
        buttons.addStretch(1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.table)
        layout.addLayout(buttons)
        if self.expression >= 0:
            self.editor = ExpressionEditor(self.base_columns())
            self.editor.edited.connect(self.on_expression)
            layout.addWidget(self.editor)
        self.table.currentCellChanged.connect(lambda row, *_: self.bind(row))
        self.rebuild(0 if rows else -1)

    def base_columns(self) -> list[str]:
        port = self.setting.columns[self.expression].port if self.expression >= 0 else ""
        return self.columns_for(port)

    def rebuild(self, select: int) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.rows))
        for r, row in enumerate(self.rows):
            for c, column in enumerate(self.setting.columns):
                self.place(r, c, column, row)
        self.fit_columns()
        self.table.blockSignals(False)
        if 0 <= select < len(self.rows):
            self.table.setCurrentCell(select, max(self.expression, 0))
        self.bind(select)

    def fit_columns(self) -> None:
        header = self.table.horizontalHeader()
        kinds = [column.kind for column in self.setting.columns]
        room = self.table.viewport().width() - FLAG_WIDTH * kinds.count(Kind.BOOLEAN)
        weights = [CHOICE_WEIGHT if kind is Kind.CHOICE else 1.0 for kind in kinds if kind is not Kind.BOOLEAN]
        sizes = iter(int(room * weight / sum(weights)) for weight in weights)
        for c, kind in enumerate(kinds):
            header.resizeSection(c, FLAG_WIDTH if kind is Kind.BOOLEAN else next(sizes))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.table.viewport() and event.type() == QEvent.Type.Resize:
            self.fit_columns()
        return super().eventFilter(watched, event)

    def place(self, r: int, c: int, column: Setting, row: Row) -> None:
        value = row.get(column.key, column.initial())
        key = column.key
        match column.kind:
            case Kind.COLUMN:
                combo = QComboBox()
                combo.setEditable(True)
                combo.addItems(self.columns_for(column.port))
                combo.setCurrentText(str(value or ""))
                combo.lineEdit().setCursorPosition(0)
                combo.currentTextChanged.connect(lambda text, row=row, key=key: self.store(row, key, text))
                self.table.setCellWidget(r, c, combo)
            case Kind.CHOICE:
                combo = choice_combo(column, value, lambda text, row=row, key=key: self.store(row, key, text))
                self.table.setCellWidget(r, c, combo)
            case Kind.BOOLEAN:
                box = QCheckBox()
                box.setChecked(bool(value))
                box.toggled.connect(lambda checked, row=row, key=key: self.store(row, key, checked))
                holder = QWidget()
                centred = QHBoxLayout(holder)
                centred.setContentsMargins(0, 0, 0, 0)
                centred.setAlignment(Qt.AlignmentFlag.AlignCenter)
                centred.addWidget(box)
                self.table.setCellWidget(r, c, holder)
            case Kind.INTEGER:
                spin = QSpinBox()
                spin.setRange(column.minimum, 2_000_000_000)
                spin.setValue(int(value or 0))
                spin.valueChanged.connect(lambda number, row=row, key=key: self.store(row, key, number))
                self.table.setCellWidget(r, c, spin)
            case Kind.EXPRESSION:
                self.table.setItem(r, c, QTableWidgetItem(str(value or "")))
            case _:
                line = QLineEdit(str(value or ""))
                line.setCursorPosition(0)
                line.textChanged.connect(lambda text, row=row, key=key: self.store(row, key, text))
                self.table.setCellWidget(r, c, line)

    def store(self, row: Row, key: str, value: object) -> None:
        row[key] = value
        self.edited.emit()

    def bind(self, index: int) -> None:
        if self.editor is None:
            return
        self.bound = index if 0 <= index < len(self.rows) else -1
        if self.bound < 0:
            self.editor.setEnabled(False)
            self.editor.set_text("")
            return
        first = self.setting.columns[0].key
        earlier = [str(row.get(first, "")) for row in self.rows[: self.bound] if row.get(first)]
        base = self.base_columns()
        self.editor.set_columns(base + [name for name in earlier if name not in base])
        self.editor.setEnabled(True)
        key = self.setting.columns[self.expression].key
        self.editor.set_text(str(self.rows[self.bound].get(key, "")))

    def on_expression(self, text: str) -> None:
        if self.bound < 0:
            return
        self.rows[self.bound][self.setting.columns[self.expression].key] = text
        item = self.table.item(self.bound, self.expression)
        if item is not None:
            item.setText(text)
        self.edited.emit()

    def current(self) -> int:
        return self.table.currentRow()

    def add(self) -> None:
        self.rows.append(self.setting.blank_row())
        self.rebuild(len(self.rows) - 1)
        self.edited.emit()

    def remove(self) -> None:
        index = self.current()
        if not 0 <= index < len(self.rows):
            return
        del self.rows[index]
        self.rebuild(min(index, len(self.rows) - 1))
        self.edited.emit()

    def move(self, step: int) -> None:
        index = self.current()
        target = index + step
        if not (0 <= index < len(self.rows) and 0 <= target < len(self.rows)):
            return
        self.rows[index], self.rows[target] = self.rows[target], self.rows[index]
        self.rebuild(target)
        self.edited.emit()

    def add_all(self) -> None:
        first = self.setting.columns[0]
        present = {row.get(first.key) for row in self.rows}
        for name in self.columns_for(first.port):
            if name in present:
                continue
            row = self.setting.blank_row()
            row[first.key] = name
            self.rows.append(row)
        self.rebuild(0 if self.rows else -1)
        self.edited.emit()
