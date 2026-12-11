# docs/ui/value_list.md
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

SELECT_ALL = "(Select all)"
NULL_LABEL = "(null)"
BLANK_LABEL = "(blank)"
INCOMPLETE = "List may be incomplete."
LIST_SIZE = QSize(256, 150)
LIST_MINIMUM = 96


def as_text(value: object) -> str | None:
    return None if value is None else str(value)


def display(value: str | None) -> str:
    if value is None:
        return NULL_LABEL
    if value == "":
        return BLANK_LABEL
    return value


class Checklist(QListWidget):
    def sizeHint(self) -> QSize:
        return LIST_SIZE


class ValueList(QWidget):
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.values: list[str | None] = []
        self.updating = False
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search")
        self.search.setClearButtonEnabled(True)
        self.list = Checklist()
        self.list.setMinimumHeight(LIST_MINIMUM)
        self.note = QLabel(INCOMPLETE)
        self.note.setObjectName("warning")
        self.note.setVisible(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.search)
        layout.addWidget(self.list)
        layout.addWidget(self.note)
        self.search.textChanged.connect(self.filter)
        self.list.itemChanged.connect(self.on_item_changed)

    def set_values(self, values: list[object], checked: set[str | None] | None, truncated: bool) -> None:
        self.updating = True
        self.values = [as_text(value) for value in values]
        self.list.clear()
        everything = QListWidgetItem(SELECT_ALL)
        everything.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
        self.list.addItem(everything)
        for value in self.values:
            item = QListWidgetItem(display(value))
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            selected = checked is None or value in checked
            item.setCheckState(Qt.CheckState.Checked if selected else Qt.CheckState.Unchecked)
            self.list.addItem(item)
        self.note.setVisible(truncated)
        self.updating = False
        self.sync_select_all()

    def rows(self) -> list[tuple[str | None, QListWidgetItem]]:
        return [(value, self.list.item(index + 1)) for index, value in enumerate(self.values)]

    def checked(self) -> list[str | None]:
        return [value for value, item in self.rows() if item.checkState() == Qt.CheckState.Checked]

    def unchecked(self) -> list[str | None]:
        return [value for value, item in self.rows() if item.checkState() != Qt.CheckState.Checked]

    def filter(self, text: str) -> None:
        needle = text.strip().lower()
        for value, item in self.rows():
            item.setHidden(bool(needle) and needle not in display(value).lower())

    def on_item_changed(self, item: QListWidgetItem) -> None:
        if self.updating:
            return
        self.updating = True
        if self.list.row(item) == 0:
            state = Qt.CheckState.Unchecked if item.checkState() == Qt.CheckState.Unchecked else Qt.CheckState.Checked
            for _, row in self.rows():
                if not row.isHidden():
                    row.setCheckState(state)
        self.updating = False
        self.sync_select_all()
        self.changed.emit()

    def sync_select_all(self) -> None:
        if self.list.count() == 0:
            return
        self.updating = True
        states = {item.checkState() for _, item in self.rows()}
        if states == {Qt.CheckState.Checked} or not states:
            summary = Qt.CheckState.Checked
        elif states == {Qt.CheckState.Unchecked}:
            summary = Qt.CheckState.Unchecked
        else:
            summary = Qt.CheckState.PartiallyChecked
        self.list.item(0).setCheckState(summary)
        self.updating = False
