# docs/ui/results.md
from collections.abc import Callable

import polars as pl
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QAbstractItemView, QComboBox, QFrame, QHeaderView, QLabel, QStackedLayout, QTableView, QWidget

from workflow.engine.messages import Message
from workflow.engine.tool import Tool
from workflow.ui.column_menu import ColumnMenu, ParseJsonRequest, RenameRequest, TypeRequest, type_menu
from workflow.ui.expand_menu import ExpandMenu, list_menu
from workflow.ui.frame_model import FrameModel, Nested
from workflow.ui.preview_header import PreviewHeader
from workflow.ui.theme import Theme

ValuesFor = Callable[[str, str, str], tuple[list[object], bool]]
ROW_HEIGHT = 28
DEFAULT_COLUMN_WIDTH = 150
MAX_COLUMN_WIDTH = 360
HEADER_EXTRA = 104
PORT_WIDTH = 120
LOADING = "Loading preview…"
NO_DATA = "No data to show."
UPSTREAM = "Upstream: "
SEPARATOR = " · "


def no_values(node: str, port: str, field: str) -> tuple[list[object], bool]:
    return [], False


class ResultsPanel(QWidget):
    column_action = Signal(str, str, object)
    state_changed = Signal(str)

    def __init__(self, theme: Theme, values_for: ValuesFor = no_values) -> None:
        super().__init__()
        self.theme = theme
        self.values_for = values_for
        self.node_id: str | None = None
        self.tool: type[Tool] | None = None
        self.frames: dict[str, pl.DataFrame] = {}
        self.full = False
        self.limit = 0
        self.state_text = ""
        self.problem = ""
        self.wanted: str | None = None
        self.ports = QComboBox()
        self.ports.setObjectName("portPicker")
        self.ports.setMinimumWidth(PORT_WIDTH)
        self.ports.setVisible(False)
        self.notice = QLabel()
        self.notice.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.notice.setWordWrap(True)
        self.notice.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.model = FrameModel(theme)
        self.header = PreviewHeader(theme)
        self.view = QTableView()
        self.view.setHorizontalHeader(self.header)
        self.view.setModel(self.model)
        self.view.setAlternatingRowColors(True)
        self.view.setShowGrid(False)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.view.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.view.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.view.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.header.setDefaultSectionSize(DEFAULT_COLUMN_WIDTH)
        self.pages = QStackedLayout(self)
        self.pages.setContentsMargins(0, 0, 0, 0)
        self.pages.addWidget(self.view)
        self.pages.addWidget(self.notice)
        self.ports.currentIndexChanged.connect(self.show_port)
        self.header.menu_requested.connect(self.open_menu)
        self.header.type_requested.connect(self.open_types)
        self.header.expand_requested.connect(self.open_expand)
        self.header.rename_requested.connect(self.rename_field)
        self.show_empty("Select a tool to preview its data.")

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.model.set_theme(theme)
        self.header.set_theme(theme)

    def reset(self, node_id: str | None, tool: type[Tool] | None) -> None:
        self.node_id = node_id
        self.tool = tool
        self.frames = {}
        self.problem = ""
        self.ports.blockSignals(True)
        self.ports.clear()
        self.ports.blockSignals(False)
        self.ports.setVisible(False)
        self.model.set_frame(pl.DataFrame())

    def show_notice(self, kind: str, text: str) -> None:
        self.notice.setObjectName(kind)
        self.notice.setText(text)
        self.notice.style().unpolish(self.notice)
        self.notice.style().polish(self.notice)
        self.pages.setCurrentWidget(self.notice)

    def show_table(self) -> None:
        self.pages.setCurrentWidget(self.view)

    def set_state(self, text: str) -> None:
        self.state_text = text
        self.state_changed.emit(text)

    def show_empty(self, text: str) -> None:
        self.reset(None, None)
        self.set_state("")
        self.show_notice("muted", text)

    def show_loading(self, node_id: str, tool: type[Tool]) -> None:
        if node_id != self.node_id:
            self.reset(node_id, tool)
            self.show_notice("muted", LOADING)
        self.set_state(LOADING)

    def show_frames(
        self,
        node_id: str,
        tool: type[Tool],
        frames: dict[str, pl.DataFrame],
        full: bool,
        limit: int,
        problem: Message | None,
    ) -> None:
        previous = self.ports.currentData() if node_id == self.node_id else None
        if previous is None and self.wanted is not None and self.wanted in frames:
            previous = self.wanted
        self.wanted = None
        self.reset(node_id, tool)
        self.frames = frames
        self.full = full
        self.limit = limit
        if problem is not None:
            self.problem = ("" if problem.node in (None, node_id) else UPSTREAM) + problem.render()
        self.ports.blockSignals(True)
        for name in frames:
            port = tool.output_port(name) or tool.input_port(name)
            self.ports.addItem(port.label if port is not None else name, name)
        if previous is not None and self.ports.findData(previous) >= 0:
            self.ports.setCurrentIndex(self.ports.findData(previous))
        self.ports.blockSignals(False)
        self.ports.setVisible(len(frames) > 1)
        if frames:
            self.show_port(self.ports.currentIndex())
        elif self.problem:
            self.set_state("")
            self.show_notice("invalid", self.problem)
        else:
            self.set_state("")
            self.show_notice("muted", NO_DATA)

    def show_port(self, index: int) -> None:
        name = self.ports.itemData(index)
        frame = self.frames.get(name)
        if frame is None or self.tool is None:
            return
        self.model.set_frame(frame)
        self.fit_headers()
        self.header.set_menus(self.tool.output_port(name) is not None)
        self.show_table()
        size = str(frame.width) + " columns"
        if self.full:
            state = format_count(frame.height) + " rows" + SEPARATOR + size + SEPARATOR + "full run"
        elif frame.height >= self.limit:
            state = "Preview" + SEPARATOR + "first " + format_count(self.limit) + " rows" + SEPARATOR + size
        else:
            state = "Preview" + SEPARATOR + format_count(frame.height) + " rows" + SEPARATOR + size
        self.set_state(state + (SEPARATOR + self.problem if self.problem else ""))

    def fit_headers(self) -> None:
        font = self.header.font()
        font.setBold(True)
        metrics = QFontMetrics(font)
        for index, series in enumerate(self.model.columns):
            wanted = metrics.horizontalAdvance(series.name) + HEADER_EXTRA
            self.header.resizeSection(index, max(DEFAULT_COLUMN_WIDTH, min(wanted, MAX_COLUMN_WIDTH)))

    def prefer(self, port: str) -> None:
        self.wanted = port

    def current_port(self) -> str | None:
        return self.ports.currentData()

    def open_menu(self, section: int, point: QPoint) -> None:
        port = self.current_port()
        if self.node_id is None or port is None:
            return
        field = self.model.name(section)
        node_id = self.node_id
        values, truncated = self.values_for(node_id, port, field)
        menu = ColumnMenu(self, self.theme, field, self.model.dtype(section), values, truncated)
        menu.chosen.connect(lambda request: self.column_action.emit(node_id, port, request))
        menu.rename_started.connect(lambda: self.header.start_rename(section))
        menu.show_at(point, self.header.height())

    def emit_action(self, request: object) -> None:
        port = self.current_port()
        if self.node_id is not None and port is not None:
            self.column_action.emit(self.node_id, port, request)

    def open_types(self, section: int, point: QPoint) -> None:
        field = self.model.name(section)
        menu = type_menu(self, self.theme, self.model.dtype(section), lambda name: self.emit_action(TypeRequest(field, name)))
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.popup(point)

    def open_expand(self, section: int, point: QPoint) -> None:
        field = self.model.name(section)
        match self.model.expand_kind(section):
            case Nested.RECORD:
                menu = ExpandMenu(self, self.theme, field, self.model.dtype(section))
                menu.chosen.connect(self.emit_action)
                menu.show_at(point, self.header.height())
            case Nested.LIST:
                list_menu(self, field, self.emit_action).popup(point)
            case Nested.JSON:
                self.emit_action(ParseJsonRequest(field))

    def rename_field(self, section: int, name: str) -> None:
        self.emit_action(RenameRequest(self.model.name(section), name))


def format_count(count: int) -> str:
    return f"{count:,}"
