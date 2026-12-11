# docs/ui/filter_dialog.md
import polars as pl
from PySide6.QtWidgets import QButtonGroup, QDialog, QHBoxLayout, QLabel, QPushButton, QRadioButton, QVBoxLayout, QWidget

from workflow.engine.messages import EngineError
from workflow.tools.conditions import AND, OR, blank_condition, condition, family
from workflow.ui.condition_widgets import NO_OPERATOR, ValueRow
from workflow.ui.value_list import as_text


class FilterDialog(QDialog):
    def __init__(
        self, parent: QWidget | None, field: str, dtype: pl.DataType, operator: str, values: list[object]
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Filter rows")
        self.field = field
        self.dtype = dtype
        kind = family(dtype)
        suggestions = [text for text in (as_text(value) for value in values) if text is not None]
        self.first = blank_condition(field)
        self.first["operator"] = operator
        self.second = blank_condition(field)
        self.second["operator"] = NO_OPERATOR
        title = QLabel("Filter rows")
        title.setObjectName("heading")
        intro = QLabel("Keep rows where '" + field + "'")
        intro.setObjectName("muted")
        self.and_button = QRadioButton(AND)
        self.or_button = QRadioButton(OR)
        self.and_button.setChecked(True)
        joins = QButtonGroup(self)
        joins.addButton(self.and_button)
        joins.addButton(self.or_button)
        join_row = QHBoxLayout()
        join_row.addWidget(self.and_button)
        join_row.addWidget(self.or_button)
        join_row.addStretch(1)
        self.error = QLabel()
        self.error.setObjectName("invalid")
        self.error.setWordWrap(True)
        ok = QPushButton("OK")
        ok.setObjectName("primary")
        ok.setDefault(True)
        cancel = QPushButton("Cancel")
        ok.clicked.connect(self.confirm)
        cancel.clicked.connect(self.reject)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(ok)
        buttons.addWidget(cancel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(intro)
        layout.addWidget(ValueRow(self.first, kind, None, suggestions, lists=False))
        layout.addLayout(join_row)
        layout.addWidget(ValueRow(self.second, kind, None, suggestions, optional=True, lists=False))
        layout.addWidget(self.error)
        layout.addLayout(buttons)
        self.resize(440, 0)

    def conditions(self) -> list[dict[str, object]]:
        chosen = [self.first]
        if self.second.get("operator"):
            self.second["join"] = OR if self.or_button.isChecked() else AND
            chosen.append(self.second)
        return chosen

    def confirm(self) -> None:
        schema = pl.Schema({self.field: self.dtype})
        try:
            for row in self.conditions():
                condition(row, schema)
        except EngineError as error:
            self.error.setText(error.message().render())
            return
        self.accept()
