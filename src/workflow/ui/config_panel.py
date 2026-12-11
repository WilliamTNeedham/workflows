# docs/ui/config_panel.md
from collections.abc import Callable
from pathlib import Path

import polars as pl
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from workflow.engine.settings import Kind, Setting
from workflow.engine.tool import Tool
from workflow.engine.workflow import Node
from workflow.ui.choice_combo import choice_combo
from workflow.ui.conditions_editor import ConditionsEditor
from workflow.ui.expression_editor import ExpressionEditor
from workflow.ui.table_editor import TableEditor
from workflow.ui.theme import Theme, tile_pixmap

ValuesFor = Callable[[str, str], tuple[list[object], bool]]
HEADER_TILE = 34
EMPTY_HINT = (
    "Select a tool on the canvas to see its properties.\n\n"
    "Drag tools in from the Tools panel, then drag from a tool's right-hand port to another tool's left-hand port to connect them."
)


def no_values(port: str, field: str) -> tuple[list[object], bool]:
    return [], False


class FileField(QWidget):
    def __init__(self, value: str, setting: Setting, base_dir: Path) -> None:
        super().__init__()
        self.setting = setting
        self.base_dir = base_dir
        self.line = QLineEdit(value)
        self.line.setPlaceholderText("Choose a file")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self.browse)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.line, 1)
        layout.addWidget(browse)

    def browse(self) -> None:
        start = str(self.base_dir / self.line.text()) if self.line.text() else str(self.base_dir)
        if self.setting.kind is Kind.FILE_SAVE:
            chosen, _ = QFileDialog.getSaveFileName(self, self.setting.label, start, self.setting.file_filter)
        else:
            chosen, _ = QFileDialog.getOpenFileName(self, self.setting.label, start, self.setting.file_filter)
        if not chosen:
            return
        path = Path(chosen)
        if path.is_relative_to(self.base_dir):
            self.line.setText(path.relative_to(self.base_dir).as_posix())
        else:
            self.line.setText(path.as_posix())


class ConfigPanel(QScrollArea):
    changed = Signal()

    def __init__(self, theme: Theme) -> None:
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.theme = theme
        self.node: Node | None = None
        self.tool: type[Tool] | None = None
        self.schemas: dict[str, list[pl.Schema]] = {}
        self.base_dir = Path.cwd()
        self.values_for: ValuesFor = no_values
        self.sections: list[tuple[Setting, QWidget]] = []
        self.name: QLineEdit | None = None
        self.show_node(None, None, {}, self.base_dir, no_values)

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.show_node(self.node, self.tool, self.schemas, self.base_dir, self.values_for)

    def show_node(
        self,
        node: Node | None,
        tool: type[Tool] | None,
        schemas: dict[str, list[pl.Schema]],
        base_dir: Path,
        values_for: ValuesFor,
    ) -> None:
        self.node = node
        self.tool = tool
        self.schemas = schemas
        self.base_dir = base_dir
        self.values_for = values_for
        self.sections = []
        self.name = None
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(6)
        if node is None or tool is None:
            hint = QLabel(EMPTY_HINT)
            hint.setObjectName("muted")
            hint.setWordWrap(True)
            layout.addWidget(hint)
            layout.addStretch(1)
            self.setWidget(content)
            return
        for setting in tool.settings:
            if setting.key not in node.config:
                node.config[setting.key] = setting.initial()
        layout.addLayout(self.header(tool))
        layout.addWidget(self.caption("Name"))
        note = QLineEdit(node.note)
        note.setPlaceholderText(tool.label)
        note.textChanged.connect(self.set_note)
        self.name = note
        layout.addWidget(note)
        if not schemas and tool.inputs:
            missing = QLabel("Connect an input to choose fields from a list.")
            missing.setObjectName("muted")
            missing.setWordWrap(True)
            layout.addWidget(missing)
        for setting in tool.settings:
            section = QWidget()
            block = QVBoxLayout(section)
            block.setContentsMargins(0, 8, 0, 0)
            block.setSpacing(6)
            if setting.kind is not Kind.BOOLEAN:
                block.addWidget(self.caption(setting.label))
            block.addWidget(self.editor(setting))
            layout.addWidget(section)
            section.setVisible(setting.visible(node.config))
            self.sections.append((setting, section))
        layout.addStretch(1)
        self.setWidget(content)

    def header(self, tool: type[Tool]) -> QVBoxLayout:
        picture = QLabel()
        picture.setPixmap(tile_pixmap(self.theme, tool.icon, tool.category, HEADER_TILE, self.devicePixelRatioF()))
        title = QLabel(tool.label)
        title.setObjectName("heading")
        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(picture)
        top.addWidget(title, 1)
        summary = QLabel(tool.summary)
        summary.setObjectName("muted")
        summary.setWordWrap(True)
        rule = QFrame()
        rule.setObjectName("rule")
        block = QVBoxLayout()
        block.setSpacing(6)
        block.addLayout(top)
        block.addWidget(summary)
        block.addSpacing(6)
        block.addWidget(rule)
        block.addSpacing(4)
        return block

    def focus_name(self) -> None:
        if self.name is not None:
            self.name.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.name.selectAll()

    def caption(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("caption")
        return label

    def columns_for(self, port: str) -> list[str]:
        return list(self.schema_for(port))

    def schema_for(self, port: str) -> dict[str, pl.DataType]:
        found = self.schemas.get(port) if port else next(iter(self.schemas.values()), None)
        merged: dict[str, pl.DataType] = {}
        for schema in found or []:
            for name, dtype in schema.items():
                merged.setdefault(name, dtype)
        return merged

    def set(self, key: str, value: object) -> None:
        if self.node is None:
            return
        self.node.config[key] = value
        for setting, section in self.sections:
            section.setVisible(setting.visible(self.node.config))
        self.changed.emit()

    def set_note(self, text: str) -> None:
        if self.node is None:
            return
        self.node.note = text
        self.changed.emit()

    def editor(self, setting: Setting) -> QWidget:
        value = self.node.config.get(setting.key)
        key = setting.key
        match setting.kind:
            case Kind.MULTILINE:
                text = QPlainTextEdit(str(value or ""))
                text.setObjectName("code")
                text.setMinimumHeight(160)
                text.textChanged.connect(lambda: self.set(key, text.toPlainText()))
                return text
            case Kind.INTEGER:
                spin = QSpinBox()
                spin.setRange(setting.minimum, 2_000_000_000)
                spin.setValue(int(value or 0))
                spin.valueChanged.connect(lambda number: self.set(key, number))
                return spin
            case Kind.NUMBER:
                spin = QDoubleSpinBox()
                spin.setRange(-1e15, 1e15)
                spin.setDecimals(4)
                spin.setValue(float(value or 0.0))
                spin.valueChanged.connect(lambda number: self.set(key, number))
                return spin
            case Kind.BOOLEAN:
                box = QCheckBox(setting.label)
                box.setChecked(bool(value))
                box.toggled.connect(lambda checked: self.set(key, checked))
                return box
            case Kind.CHOICE:
                return choice_combo(setting, value, lambda text: self.set(key, text))
            case Kind.FILE_OPEN | Kind.FILE_SAVE:
                field = FileField(str(value or ""), setting, self.base_dir)
                field.line.textChanged.connect(lambda text: self.set(key, text))
                return field
            case Kind.COLUMN:
                combo = QComboBox()
                combo.setEditable(True)
                combo.addItems(self.columns_for(setting.port))
                combo.setCurrentText(str(value or ""))
                combo.lineEdit().setCursorPosition(0)
                combo.currentTextChanged.connect(lambda text: self.set(key, text))
                return combo
            case Kind.COLUMNS:
                return self.column_list(setting, list(value or []))
            case Kind.EXPRESSION:
                editor = ExpressionEditor(self.columns_for(setting.port) + list(setting.extra_fields), setting.row_references)
                editor.set_text(str(value or ""))
                editor.edited.connect(lambda text: self.set(key, text))
                return editor
            case Kind.TABLE:
                rows = value if isinstance(value, list) else []
                self.node.config[key] = rows
                table = TableEditor(setting, rows, self.columns_for)
                table.edited.connect(self.changed.emit)
                return table
            case Kind.CONDITIONS:
                rows = value if isinstance(value, list) else []
                self.node.config[key] = rows
                port = setting.port
                conditions = ConditionsEditor(
                    rows, self.schema_for(port), lambda field: self.values_for(port, field), self.theme
                )
                conditions.edited.connect(self.changed.emit)
                return conditions
        line = QLineEdit(str(value or ""))
        line.textChanged.connect(lambda text: self.set(key, text))
        return line

    def column_list(self, setting: Setting, selected: list[str]) -> QListWidget:
        names = self.columns_for(setting.port)
        names += [name for name in selected if name not in names]
        widget = QListWidget()
        widget.setMaximumHeight(180)
        for name in names:
            item = QListWidgetItem(name)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in selected else Qt.CheckState.Unchecked)
            widget.addItem(item)
        key = setting.key

        def store(_: QListWidgetItem) -> None:
            chosen = [
                widget.item(index).text()
                for index in range(widget.count())
                if widget.item(index).checkState() == Qt.CheckState.Checked
            ]
            self.set(key, chosen)

        widget.itemChanged.connect(store)
        return widget
