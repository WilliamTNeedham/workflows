# docs/ui/column_menu.md
from collections.abc import Callable
from dataclasses import dataclass

import polars as pl
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMenu, QPushButton, QScrollArea, QVBoxLayout, QWidget

from workflow.engine.datatypes import COMMON_TYPES, MORE_TYPES, TYPE_LABELS, TYPES
from workflow.formula.lexer import field_reference
from workflow.tools.conditions import AND, Family, blank_condition, family
from workflow.ui.condition_widgets import choosable
from workflow.ui.filter_dialog import FilterDialog
from workflow.ui.popup import place_popup
from workflow.ui.theme import Theme, type_icon_name
from workflow.ui.transforms import TEXT, TRANSFORMS, Transform, accepts_text_tools, ask_argument, expression, group_of
from workflow.ui.value_list import ValueList

FILTER_MENUS: dict[Family, str] = {
    Family.TEXT: "Text filters",
    Family.NUMBER: "Number filters",
    Family.DATE: "Date filters",
    Family.BOOLEAN: "Filters",
    Family.OTHER: "Filters",
}


COPY_SUFFIX = " - Copy"
MENU_WIDTH = 300
ACTIONS_MINIMUM = 96
BORDER = 1


@dataclass(frozen=True, slots=True)
class SortRequest:
    field: str
    descending: bool


@dataclass(frozen=True, slots=True)
class RenameRequest:
    field: str
    name: str


@dataclass(frozen=True, slots=True)
class TypeRequest:
    field: str
    type_name: str


@dataclass(frozen=True, slots=True)
class RemoveRequest:
    field: str
    others: bool


@dataclass(frozen=True, slots=True)
class FillRequest:
    field: str
    up: bool


@dataclass(frozen=True, slots=True)
class FormulaRequest:
    field: str
    expression: str
    type_name: str = ""
    output: str = ""


@dataclass(frozen=True, slots=True)
class ExpandRequest:
    field: str
    keys: tuple[str, ...]
    prefix: bool


@dataclass(frozen=True, slots=True)
class ExplodeRequest:
    field: str


@dataclass(frozen=True, slots=True)
class ParseJsonRequest:
    field: str


@dataclass(frozen=True, slots=True)
class DuplicatesRequest:
    field: str
    keep: bool


@dataclass(frozen=True, slots=True)
class ReplaceRequest:
    field: str


@dataclass(frozen=True, slots=True)
class SplitRequest:
    field: str


@dataclass(frozen=True, slots=True)
class GroupRequest:
    field: str


@dataclass(frozen=True, slots=True)
class UnpivotRequest:
    field: str


@dataclass(frozen=True, slots=True)
class FilterRequest:
    conditions: tuple[dict[str, object], ...]

    def has_or(self) -> bool:
        return any(row.get("join") != AND for row in self.conditions[1:])


def list_condition(field: str, checked: list[str | None], unchecked: list[str | None]) -> dict[str, object]:
    row = blank_condition(field)
    if len(unchecked) < len(checked):
        row["operator"] = "not_one_of"
        row["values"] = unchecked
    else:
        row["operator"] = "one_of"
        row["values"] = checked
    return row


def type_name(dtype: pl.DataType) -> str:
    base = dtype.base_type()
    return next((name for name, known in TYPES.items() if known.base_type() == base), "")


def add_types(menu: QMenu, names: tuple[str, ...], current: str, theme: Theme, choose: Callable[[str], None]) -> None:
    for name in names:
        icon = theme.icon(type_icon_name(TYPES[name]), "icon_muted")
        action = menu.addAction(icon, TYPE_LABELS[name], lambda checked=False, chosen=name: choose(chosen))
        if name == current:
            font = action.font()
            font.setBold(True)
            action.setFont(font)
            action.setEnabled(False)


def type_menu(parent: QWidget, theme: Theme, dtype: pl.DataType, choose: Callable[[str], None]) -> QMenu:
    menu = QMenu(parent)
    current = type_name(dtype)
    add_types(menu, COMMON_TYPES, current, theme, choose)
    menu.addSeparator()
    more = menu.addMenu("More types")
    add_types(more, MORE_TYPES, current, theme, choose)
    return menu


class ColumnMenu(QFrame):
    chosen = Signal(object)
    rename_started = Signal()

    def __init__(
        self, parent: QWidget, theme: Theme, field: str, dtype: pl.DataType, values: list[object], truncated: bool
    ) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("popup")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.theme = theme
        self.field = field
        self.dtype = dtype
        self.kind = family(dtype)
        self.sample = values
        actions = QWidget()
        actions.setObjectName("actions")
        column = QVBoxLayout(actions)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        column.addWidget(self.action(theme, "sort_ascending.svg", "Sort ascending", lambda: self.finish(SortRequest(field, False))))
        column.addWidget(self.action(theme, "sort_descending.svg", "Sort descending", lambda: self.finish(SortRequest(field, True))))
        column.addWidget(self.rule())
        column.addWidget(self.action(theme, "rename.svg", "Rename…", self.start_rename))
        types = self.action(theme, "change_type.svg", "Change type", None)
        types.setMenu(type_menu(types, theme, dtype, lambda name: self.finish(TypeRequest(field, name))))
        column.addWidget(types)
        group = group_of(dtype)
        if group:
            column.addWidget(self.transform_button(group))
        column.addWidget(self.action(theme, "duplicate.svg", "Duplicate column", self.duplicate))
        column.addWidget(self.rule())
        column.addWidget(self.action(theme, "remove_column.svg", "Remove column", lambda: self.finish(RemoveRequest(field, False))))
        column.addWidget(self.action(theme, "keep_column.svg", "Remove other columns", lambda: self.finish(RemoveRequest(field, True))))
        fill = self.action(theme, "fill_down.svg", "Fill", None)
        fill_menu = QMenu(fill)
        fill_menu.addAction(theme.icon("fill_down.svg"), "Down", lambda: self.finish(FillRequest(field, False)))
        fill_menu.addAction(theme.icon("fill_up.svg"), "Up", lambda: self.finish(FillRequest(field, True)))
        fill.setMenu(fill_menu)
        column.addWidget(fill)
        column.addWidget(self.rule())
        filters = self.action(theme, "filter.svg", FILTER_MENUS[self.kind], None)
        menu = QMenu(filters)
        menu.addAction("Remove empty", self.remove_empty)
        menu.addSeparator()
        for op in choosable(self.kind, False):
            menu.addAction(
                op.label_for(self.kind).capitalize() + "…", lambda checked=False, key=op.key: self.open_dialog(key)
            )
        filters.setMenu(menu)
        column.addWidget(filters)
        if accepts_text_tools(dtype):
            column.addWidget(self.action(theme, "find_replace.svg", "Replace values…", lambda: self.finish(ReplaceRequest(field))))
            column.addWidget(self.action(theme, "text_to_columns.svg", "Split by delimiter", lambda: self.finish(SplitRequest(field))))
        more = self.action(theme, "more.svg", "More", None)
        more_menu = QMenu(more)
        more_menu.addAction(theme.icon("unique.svg"), "Remove duplicates", lambda: self.finish(DuplicatesRequest(field, False)))
        more_menu.addAction(theme.icon("duplicates.svg"), "Keep duplicates", lambda: self.finish(DuplicatesRequest(field, True)))
        more_menu.addSeparator()
        more_menu.addAction(theme.icon("group_by.svg"), "Group by", lambda: self.finish(GroupRequest(field)))
        more_menu.addAction(theme.icon("unpivot.svg"), "Unpivot other columns", lambda: self.finish(UnpivotRequest(field)))
        more.setMenu(more_menu)
        column.addWidget(more)
        scroll = QScrollArea()
        scroll.setObjectName("actionsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumHeight(ACTIONS_MINIMUM)
        scroll.setWidget(actions)
        self.actions_area = scroll
        self.values = ValueList()
        self.values.set_values(values, None, truncated)
        ok = QPushButton("OK")
        ok.setObjectName("primary")
        cancel = QPushButton("Cancel")
        ok.clicked.connect(self.apply_values)
        cancel.clicked.connect(self.close)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(ok)
        buttons.addWidget(cancel)
        body = QVBoxLayout()
        body.setContentsMargins(0, 6, 0, 0)
        body.addWidget(self.values, 1)
        body.addLayout(buttons)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 8)
        layout.setSpacing(2)
        layout.addWidget(scroll, 1)
        layout.addWidget(self.rule())
        layout.addLayout(body)
        self.ensurePolished()
        self.fit_actions()

    def fit_actions(self) -> None:
        wanted = self.actions_area.widget().sizeHint().height()
        others = self.layout().sizeHint().height() - self.actions_area.sizeHint().height()
        self.resize(MENU_WIDTH, wanted + others + 2 * BORDER)

    def action(self, theme: Theme, icon: str, text: str, slot) -> QPushButton:
        button = QPushButton(theme.icon(icon), "  " + text)
        button.setObjectName("subtle")
        if slot is not None:
            button.clicked.connect(slot)
        else:
            button.setProperty("submenu", True)
        return button

    def transform_button(self, group: str) -> QPushButton:
        button = self.action(self.theme, "transform.svg", "Transform", None)
        menu = QMenu(button)
        for transform in TRANSFORMS[group]:
            menu.addAction(transform.label, lambda checked=False, chosen=transform: self.run_transform(chosen))
        if group == TEXT:
            menu.addSeparator()
            menu.addAction("Parse JSON", lambda: self.finish(ParseJsonRequest(self.field)))
        button.setMenu(menu)
        return button

    def run_transform(self, transform: Transform) -> None:
        self.hide()
        arg = ask_argument(self.parentWidget(), transform)
        if arg is None:
            self.close()
            return
        self.finish(FormulaRequest(self.field, expression(transform, self.field, arg)))

    def duplicate(self) -> None:
        self.finish(FormulaRequest(self.field, field_reference(self.field), "", self.field + COPY_SUFFIX))

    def rule(self) -> QFrame:
        line = QFrame()
        line.setObjectName("rule")
        return line

    def finish(self, request: object) -> None:
        self.chosen.emit(request)
        self.close()

    def start_rename(self) -> None:
        self.close()
        self.rename_started.emit()

    def remove_empty(self) -> None:
        row = blank_condition(self.field)
        row["operator"] = "is_not_empty" if self.kind is Family.TEXT else "is_not_null"
        self.finish(FilterRequest((row,)))

    def apply_values(self) -> None:
        checked = self.values.checked()
        unchecked = self.values.unchecked()
        if not unchecked:
            self.close()
            return
        self.finish(FilterRequest((list_condition(self.field, checked, unchecked),)))

    def open_dialog(self, operator: str) -> None:
        self.hide()
        dialog = FilterDialog(self.parentWidget(), self.field, self.dtype, operator, self.sample)
        if dialog.exec():
            self.chosen.emit(FilterRequest(tuple(dialog.conditions())))
        self.close()

    def show_at(self, point: QPoint, above: int = 0) -> None:
        place_popup(self, point, above)
        self.show()
        self.values.search.setFocus()
