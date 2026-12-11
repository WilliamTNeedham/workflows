# docs/ui/preview_header.md
from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QHeaderView

from workflow.ui.frame_model import FrameModel
from workflow.ui.name_editor import NameEditor
from workflow.ui.theme import Theme

ARROW = 14
TYPE_AREA = 26
CLICK_SLOP = 4
EXPAND_GAP = 4
HIT_X = 6
HIT_Y = 8


class PreviewHeader(QHeaderView):
    menu_requested = Signal(int, QPoint)
    type_requested = Signal(int, QPoint)
    expand_requested = Signal(int, QPoint)
    rename_requested = Signal(int, str)

    def __init__(self, theme: Theme) -> None:
        super().__init__(Qt.Orientation.Horizontal)
        self.theme = theme
        self.menus = True
        self.pressed_at: QPoint | None = None
        self.editor: NameEditor | None = None
        self.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.setHighlightSections(False)
        self.setSectionsClickable(True)
        self.setMinimumSectionSize(72)

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.viewport().update()

    def set_menus(self, enabled: bool) -> None:
        self.menus = enabled
        self.viewport().update()

    def arrow_rect(self, section: QRect) -> QRect:
        return QRect(section.right() - ARROW - 6, section.center().y() - ARROW // 2, ARROW, ARROW)

    def expand_rect(self, section: QRect) -> QRect:
        return self.arrow_rect(section).translated(-ARROW - EXPAND_GAP, 0)

    def expandable(self, index: int) -> bool:
        model = self.model()
        return self.menus and isinstance(model, FrameModel) and model.expand_kind(index) is not None

    def hit(self, rect: QRect, point: QPoint) -> bool:
        return rect.adjusted(-HIT_X, -HIT_Y, HIT_X, HIT_Y).contains(point)

    def type_rect(self, section: QRect) -> QRect:
        return QRect(section.left(), section.top(), TYPE_AREA, section.height())

    def section_rect(self, index: int) -> QRect:
        return QRect(self.sectionViewportPosition(index), 0, self.sectionSize(index), self.height())

    def paintSection(self, painter: QPainter, rect: QRect, index: int) -> None:
        painter.save()
        super().paintSection(painter, rect, index)
        painter.restore()
        if self.menus:
            self.theme.icon("chevron_down.svg", "icon_muted").paint(painter, self.arrow_rect(rect))
        if self.expandable(index):
            self.theme.icon("expand.svg", "icon_muted").paint(painter, self.expand_rect(rect))

    def mousePressEvent(self, event) -> None:
        self.pressed_at = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        point = event.position().toPoint()
        start = self.pressed_at
        self.pressed_at = None
        if not self.menus or event.button() != Qt.MouseButton.LeftButton or start is None:
            return
        if (point - start).manhattanLength() > CLICK_SLOP:
            return
        index = self.logicalIndexAt(point)
        if index < 0:
            return
        section = self.section_rect(index)
        below = self.mapToGlobal(QPoint(section.left(), section.bottom() + 1))
        if self.hit(self.arrow_rect(section), point):
            self.menu_requested.emit(index, below)
        elif self.expandable(index) and self.hit(self.expand_rect(section), point):
            self.expand_requested.emit(index, below)
        elif self.type_rect(section).contains(point):
            self.type_requested.emit(index, below)

    def mouseDoubleClickEvent(self, event) -> None:
        point = event.position().toPoint()
        index = self.logicalIndexAt(point)
        section = self.section_rect(index) if index >= 0 else QRect()
        if not self.menus or event.button() != Qt.MouseButton.LeftButton or index < 0:
            super().mouseDoubleClickEvent(event)
            return
        on_button = self.hit(self.arrow_rect(section), point) or (self.expandable(index) and self.hit(self.expand_rect(section), point))
        if on_button or self.type_rect(section).contains(point):
            event.accept()
            return
        self.start_rename(index)
        event.accept()

    def start_rename(self, index: int) -> None:
        if self.editor is not None:
            self.editor.cancel()
        model = self.model()
        if model is None or not 0 <= index < self.count():
            return
        name = str(model.headerData(index, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole))
        section = self.section_rect(index)
        editor = NameEditor(self.viewport(), name)
        reserved = ARROW + 10 + (ARROW + EXPAND_GAP if self.expandable(index) else 0)
        editor.setGeometry(section.adjusted(TYPE_AREA, 2, -reserved, -2))
        editor.committed.connect(lambda text: self.finish_rename(index, name, text))
        editor.destroyed.connect(self.forget_editor)
        self.editor = editor
        editor.open()

    def finish_rename(self, index: int, old: str, new: str) -> None:
        if new and new != old:
            self.rename_requested.emit(index, new)

    def forget_editor(self) -> None:
        self.editor = None
