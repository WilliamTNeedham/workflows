# docs/ui/palette.md
from collections.abc import Sequence

from PySide6.QtCore import QByteArray, QMimeData, QModelIndex, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QFont, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QLineEdit,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from workflow.engine.tool import Tool
from workflow.ui.canvas import TOOL_MIME
from workflow.ui.theme import Theme, paint_tile, ui_font

KEY_ROLE = Qt.ItemDataRole.UserRole
ICON_ROLE = Qt.ItemDataRole.UserRole + 1
CATEGORY_ROLE = Qt.ItemDataRole.UserRole + 2
GROUP_HEIGHT = 34
TOOL_HEIGHT = 36
INSET = 6
PILL_RADIUS = 7.0
TILE = 26
CHEVRON = 12

class PaletteDelegate(QStyledItemDelegate):
    def __init__(self, tree: "ToolTree") -> None:
        super().__init__(tree)
        self.tree = tree
        self.label_font = ui_font(9.0)
        self.group_font = ui_font(8.5, QFont.Weight.DemiBold)
        self.count_font = ui_font(8.0)

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        return QSize(0, GROUP_HEIGHT if index.data(KEY_ROLE) is None else TOOL_HEIGHT)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        theme = self.tree.theme
        if theme is None:
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = option.rect
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if index.data(KEY_ROLE) is None:
            self.paint_group(painter, rect, index, theme, hovered)
        else:
            self.paint_tool(painter, rect, index, theme, hovered, bool(option.state & QStyle.StateFlag.State_Selected))
        painter.restore()

    def paint_group(self, painter: QPainter, rect: QRect, index: QModelIndex, theme: Theme, hovered: bool) -> None:
        expanded = self.tree.isExpanded(index)
        chevron = QRect(rect.left() + INSET + 6, rect.center().y() - CHEVRON // 2 + 2, CHEVRON, CHEVRON)
        tone = "icon" if hovered else "icon_muted"
        theme.icon("chevron_down.svg" if expanded else "chevron_right.svg", tone).paint(painter, chevron)
        painter.setFont(self.group_font)
        painter.setPen(theme.color("text" if hovered else "text_muted"))
        text = QRect(chevron.right() + 8, rect.top() + 4, rect.width() - 80, rect.height() - 4)
        painter.drawText(text, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, index.data(Qt.ItemDataRole.DisplayRole))
        painter.setFont(self.count_font)
        painter.setPen(theme.color("text_faint"))
        count = QRect(rect.right() - 48, rect.top() + 4, 48 - INSET - 8, rect.height() - 4)
        painter.drawText(count, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(self.tree.visible_children(index)))

    def paint_tool(self, painter: QPainter, rect: QRect, index: QModelIndex, theme: Theme, hovered: bool, selected: bool) -> None:
        pill = QRectF(rect).adjusted(INSET, 1.0, -INSET, -1.0)
        if selected or hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(theme.color("active" if selected else "hover"))
            painter.drawRoundedRect(pill, PILL_RADIUS, PILL_RADIUS)
        tile = QRectF(pill.left() + 6, pill.center().y() - TILE / 2, TILE, TILE)
        paint_tile(painter, tile, theme, index.data(ICON_ROLE), index.data(CATEGORY_ROLE))
        painter.setFont(self.label_font)
        painter.setPen(theme.color("text"))
        left = tile.right() + 10
        text = QRectF(left, pill.top(), pill.right() - left - 6, pill.height())
        label = painter.fontMetrics().elidedText(index.data(Qt.ItemDataRole.DisplayRole), Qt.TextElideMode.ElideRight, int(text.width()))
        painter.drawText(text, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)


class ToolTree(QTreeWidget):
    def __init__(self, tools: Sequence[type[Tool]], categories: Sequence[str]) -> None:
        super().__init__()
        self.setObjectName("palette")
        self.theme: Theme | None = None
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setIndentation(0)
        self.setAnimated(True)
        self.setMouseTracking(True)
        self.setUniformRowHeights(False)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setItemDelegate(PaletteDelegate(self))
        self.groups: list[QTreeWidgetItem] = []
        for category in categories:
            group = QTreeWidgetItem([category])
            group.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.addTopLevelItem(group)
            self.groups.append(group)
            for tool in tools:
                if tool.category != category:
                    continue
                item = QTreeWidgetItem([tool.label])
                item.setToolTip(0, tool.summary)
                item.setData(0, KEY_ROLE, tool.key)
                item.setData(0, ICON_ROLE, tool.icon)
                item.setData(0, CATEGORY_ROLE, tool.category)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsDragEnabled)
                group.addChild(item)
        self.expandAll()
        self.itemClicked.connect(self.on_click)

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.viewport().update()

    def visible_children(self, index: QModelIndex) -> int:
        return sum(not self.isRowHidden(row, index) for row in range(self.model().rowCount(index)))

    def on_click(self, item: QTreeWidgetItem, column: int) -> None:
        if item.parent() is None:
            item.setExpanded(not item.isExpanded())

    def mimeTypes(self) -> list[str]:
        return [TOOL_MIME]

    def mimeData(self, items: Sequence[QTreeWidgetItem]) -> QMimeData:
        mime = QMimeData()
        key = items[0].data(0, KEY_ROLE) if items else None
        if key:
            mime.setData(TOOL_MIME, QByteArray(key.encode("utf-8")))
        return mime

    def filter(self, text: str) -> None:
        needle = text.strip().lower()
        for group in self.groups:
            visible = 0
            for index in range(group.childCount()):
                child = group.child(index)
                shown = not needle or needle in child.text(0).lower() or needle in child.toolTip(0).lower()
                child.setHidden(not shown)
                visible += shown
            group.setHidden(visible == 0)
            if needle:
                group.setExpanded(True)
        self.viewport().update()


class ToolPalette(QWidget):
    tool_activated = Signal(str)

    def __init__(self, tools: Sequence[type[Tool]], categories: Sequence[str]) -> None:
        super().__init__()
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("Search tools")
        self.search.setClearButtonEnabled(True)
        self.search_icon = QAction(self.search)
        self.search.addAction(self.search_icon, QLineEdit.ActionPosition.LeadingPosition)
        self.tree = ToolTree(tools, categories)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 0)
        layout.setSpacing(6)
        layout.addWidget(self.search)
        layout.addWidget(self.tree)
        self.search.textChanged.connect(self.tree.filter)
        self.tree.itemDoubleClicked.connect(self.on_double_click)

    def set_theme(self, theme: Theme) -> None:
        self.search_icon.setIcon(theme.icon("search.svg", "icon_muted"))
        self.tree.set_theme(theme)

    def on_double_click(self, item: QTreeWidgetItem, column: int) -> None:
        key = item.data(0, KEY_ROLE)
        if key:
            self.tool_activated.emit(key)
