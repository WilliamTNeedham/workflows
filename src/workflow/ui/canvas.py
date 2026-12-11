# docs/ui/canvas.md
from collections.abc import Mapping
from functools import cache

import polars as pl
from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QFont, QFontMetrics, QPainter, QPainterPath, QPainterPathStroker, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsObject,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsView,
    QStyleOptionGraphicsItem,
    QWidget,
)

from workflow.engine.executor import RunResult
from workflow.engine.messages import EngineError, Level
from workflow.engine.tool import Port, Tool
from workflow.engine.workflow import Connection, Node, Workflow
from workflow.ui.theme import Theme, paint_tile, ui_font

CARD_WIDTH = 184.0
CARD_HEIGHT = 52.0
RADIUS = 9.0
PORT_RADIUS = 4.5
PORT_HOVER_RADIUS = 6.0
TILE = 30.0
SHADOW: tuple[tuple[float, float, float], ...] = ((1.0, 0.0, 1.0), (3.0, 1.5, 0.55), (7.0, 4.0, 0.3))
RING = 3.0
ZOOM_MS = 140
MORE = 20.0
MORE_ICON = 14
PORT_HIT = 18.0
SNAP = 8.0
GRID = 16
STEP_GAP = 64.0
DUPLICATE_OFFSET = 32.0
CLICK_SLOP = 4.0
SELECT_MODIFIERS = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
REUSED = " · reused"
TOOL_MIME = "application/x-workflow-tool"
ZOOM_RANGE = (0.25, 2.5)
FIT_RANGE = (0.75, 1.0)
FIT_MARGIN = 60.0
EMPTY_HINT = "Drag tools here from the Tools panel to start"


@cache
def title_font() -> QFont:
    return ui_font(9.0, QFont.Weight.DemiBold)


@cache
def detail_font() -> QFont:
    return ui_font(8.0)


@cache
def mark_font() -> QFont:
    return ui_font(7.0, QFont.Weight.DemiBold)


def curve(start: QPointF, end: QPointF) -> QPainterPath:
    path = QPainterPath(start)
    reach = max(abs(end.x() - start.x()) * 0.5, 36.0)
    path.cubicTo(start + QPointF(reach, 0.0), end - QPointF(reach, 0.0), end)
    return path


def row_counts(frames: Mapping[str, pl.DataFrame], tool: type[Tool]) -> str:
    counts = [frames[port.name].height for port in tool.outputs if port.name in frames]
    if not counts:
        counts = [frame.height for frame in frames.values()]
    return " / ".join(f"{count:,}" for count in counts) + " rows"


class PortItem(QGraphicsItem):
    def __init__(self, owner: "NodeItem", port: Port, incoming: bool, middle: float) -> None:
        super().__init__(owner)
        self.owner = owner
        self.port = port
        self.incoming = incoming
        self.hovered = False
        self.setPos(0.0 if incoming else CARD_WIDTH, middle)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setToolTip(port.label)
        self.setZValue(1)

    def boundingRect(self) -> QRectF:
        return QRectF(-PORT_HIT / 2, -PORT_HIT / 2, PORT_HIT, PORT_HIT)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        theme = self.scene().theme
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        radius = PORT_HOVER_RADIUS if self.hovered else PORT_RADIUS
        painter.setPen(QPen(theme.color("accent" if self.hovered else "port"), 1.5))
        painter.setBrush(theme.color("accent" if self.hovered else "node"))
        painter.drawEllipse(QPointF(0.0, 0.0), radius, radius)

    def anchor(self) -> QPointF:
        return self.scenePos()

    def hoverEnterEvent(self, event) -> None:
        self.hovered = True
        self.update()

    def hoverLeaveEvent(self, event) -> None:
        self.hovered = False
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            event.ignore()
            return
        self.scene().begin_wire(self)
        event.accept()

    def mouseMoveEvent(self, event) -> None:
        self.scene().drag_wire(event.scenePos())

    def mouseReleaseEvent(self, event) -> None:
        self.scene().end_wire(event.scenePos())


class NodeItem(QGraphicsObject):
    def __init__(self, node: Node, tool: type[Tool]) -> None:
        super().__init__()
        self.node = node
        self.tool = tool
        self.status = ""
        self.error = False
        self.wires: list[WireItem] = []
        self.hovered = False
        self.more_hovered = False
        self.setAcceptHoverEvents(True)
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setPos(node.x, node.y)
        self.setToolTip(tool.label + " — " + tool.summary)
        self.inputs = self.ports(tool.inputs, True)
        self.outputs = self.ports(tool.outputs, False)
        self.marked_inputs = len(tool.inputs) > 1
        self.marked_outputs = len(tool.outputs) > 1

    def ports(self, ports: tuple[Port, ...], incoming: bool) -> dict[str, PortItem]:
        step = CARD_HEIGHT / (len(ports) + 1)
        return {port.name: PortItem(self, port, incoming, step * (i + 1)) for i, port in enumerate(ports)}

    def boundingRect(self) -> QRectF:
        return QRectF(-8.0, -8.0, CARD_WIDTH + 16.0, CARD_HEIGHT + 20.0)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.0, 0.0, CARD_WIDTH, CARD_HEIGHT), RADIUS, RADIUS)
        return path

    def title(self) -> str:
        return self.node.note or self.tool.label

    def tile_left(self) -> float:
        return 18.0 if self.marked_inputs else 11.0

    def text_left(self) -> float:
        return self.tile_left() + TILE + 10.0

    def right_edge(self) -> float:
        return CARD_WIDTH - (18.0 if self.marked_outputs else 8.0)

    def more_rect(self) -> QRectF:
        return QRectF(self.right_edge() - MORE, (CARD_HEIGHT - MORE) / 2, MORE, MORE)

    def shows_more(self) -> bool:
        return self.hovered or self.isSelected()

    def detail(self) -> str:
        if self.error:
            return "Failed"
        if self.status:
            return self.status
        return self.tool.label if self.node.note else self.tool.category

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        theme: Theme = self.scene().theme
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QRectF(0.0, 0.0, CARD_WIDTH, CARD_HEIGHT)
        painter.setPen(Qt.PenStyle.NoPen)
        shadow = theme.color("node_shadow")
        strength = shadow.alphaF()
        for offset, spread, share in SHADOW:
            shadow.setAlphaF(strength * share)
            painter.setBrush(shadow)
            painter.drawRoundedRect(card.adjusted(-spread, offset - spread, spread, offset + spread), RADIUS + spread, RADIUS + spread)
        selected = self.isSelected()
        if selected or self.error:
            ring = theme.color("danger" if self.error else "accent")
            ring.setAlphaF(0.22)
            painter.setPen(QPen(ring, RING))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            grow = RING / 2 + 0.5
            painter.drawRoundedRect(card.adjusted(-grow, -grow, grow, grow), RADIUS + grow, RADIUS + grow)
        if self.error:
            pen = QPen(theme.color("danger"), 1.5)
        elif selected:
            pen = QPen(theme.color("accent"), 1.5)
        else:
            pen = QPen(theme.color("node_hover" if self.hovered else "node_border"), 1.0)
        painter.setPen(pen)
        painter.setBrush(theme.color("node"))
        painter.drawRoundedRect(card, RADIUS, RADIUS)
        paint_tile(painter, QRectF(self.tile_left(), (CARD_HEIGHT - TILE) / 2, TILE, TILE), theme, self.tool.icon, self.tool.category)
        text_left = self.text_left()
        width = self.more_rect().left() - 4.0 - text_left
        if self.shows_more():
            more = self.more_rect()
            if self.more_hovered:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(theme.color("hover"))
                painter.drawRoundedRect(more, 5.0, 5.0)
            icon = more.center()
            tone = "icon" if self.more_hovered else "icon_muted"
            theme.icon("more.svg", tone).paint(painter, QRectF(icon.x() - MORE_ICON / 2, icon.y() - MORE_ICON / 2, MORE_ICON, MORE_ICON).toRect())
        painter.setFont(title_font())
        painter.setPen(theme.color("node_text"))
        title = QFontMetrics(title_font()).elidedText(self.title(), Qt.TextElideMode.ElideRight, int(width))
        painter.drawText(QRectF(text_left, 8.0, width, 18.0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title)
        painter.setFont(detail_font())
        painter.setPen(theme.color("danger" if self.error else "node_detail"))
        detail = QFontMetrics(detail_font()).elidedText(self.detail(), Qt.TextElideMode.ElideRight, int(width))
        painter.drawText(QRectF(text_left, 26.0, width, 16.0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, detail)
        painter.setFont(mark_font())
        painter.setPen(theme.color("text_faint"))
        if self.marked_inputs:
            for item in self.inputs.values():
                painter.drawText(QRectF(6.0, item.pos().y() - 7.0, 10.0, 14.0), Qt.AlignmentFlag.AlignCenter, item.port.mark)
        if self.marked_outputs:
            for item in self.outputs.values():
                painter.drawText(
                    QRectF(CARD_WIDTH - 16.0, item.pos().y() - 7.0, 10.0, 14.0), Qt.AlignmentFlag.AlignCenter, item.port.mark
                )

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: object) -> object:
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            return QPointF(round(value.x() / SNAP) * SNAP, round(value.y() / SNAP) * SNAP)
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.node.x = self.pos().x()
            self.node.y = self.pos().y()
            for wire in self.wires:
                wire.refresh()
            scene = self.scene()
            if scene is not None:
                scene.edited.emit(False)
        return super().itemChange(change, value)

    def hoverEnterEvent(self, event) -> None:
        self.hovered = True
        self.more_hovered = self.more_rect().contains(event.pos())
        self.update()

    def hoverMoveEvent(self, event) -> None:
        inside = self.more_rect().contains(event.pos())
        if inside != self.more_hovered:
            self.more_hovered = inside
            self.update()

    def hoverLeaveEvent(self, event) -> None:
        self.hovered = False
        self.more_hovered = False
        self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.shows_more() and self.more_rect().contains(event.pos()):
            scene = self.scene()
            scene.clearSelection()
            self.setSelected(True)
            scene.menu_requested.emit(self.node.id, event.screenPos(), event.scenePos())
            event.accept()
            return
        super().mousePressEvent(event)

    def set_status(self, text: str, error: bool) -> None:
        self.status = text
        self.error = error
        self.update()


class WireItem(QGraphicsPathItem):
    def __init__(self, connection: Connection, source: PortItem, target: PortItem) -> None:
        super().__init__()
        self.connection = connection
        self.source = source
        self.target = target
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setZValue(-1)
        self.setPen(QPen(Qt.GlobalColor.gray, 3.0))
        self.refresh()

    def refresh(self) -> None:
        self.setPath(curve(self.source.anchor(), self.target.anchor()))

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(12.0)
        return stroker.createStroke(self.path())

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        theme = self.scene().theme
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        selected = self.isSelected()
        pen = QPen(theme.color("accent" if selected else "wire"), 2.5 if selected else 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(self.path())


class CanvasScene(QGraphicsScene):
    node_selected = Signal(object)
    edited = Signal(bool)
    notice = Signal(object)
    menu_requested = Signal(object, QPoint, QPointF)

    def __init__(self, registry: Mapping[str, type[Tool]], theme: Theme) -> None:
        super().__init__()
        self.registry = registry
        self.theme = theme
        self.workflow = Workflow()
        self.nodes: dict[str, NodeItem] = {}
        self.wires: list[WireItem] = []
        self.pending: QGraphicsPathItem | None = None
        self.pending_port: PortItem | None = None
        self.setSceneRect(-4000.0, -4000.0, 8000.0, 8000.0)
        self.selectionChanged.connect(self.on_selection)

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.update()

    def load(self, workflow: Workflow) -> None:
        self.blockSignals(True)
        self.clear()
        self.blockSignals(False)
        self.nodes = {}
        self.wires = []
        self.pending = None
        self.pending_port = None
        self.workflow = workflow
        for node in workflow.nodes.values():
            self.place(node)
        self.sync_wires()
        self.node_selected.emit(None)

    def place(self, node: Node) -> NodeItem | None:
        tool = self.registry.get(node.tool)
        if tool is None:
            return None
        item = NodeItem(node, tool)
        self.addItem(item)
        self.nodes[node.id] = item
        return item

    def add_node(self, key: str, position: QPointF) -> None:
        node = self.workflow.add(key, position.x() - CARD_WIDTH / 2, position.y() - CARD_HEIGHT / 2)
        item = self.place(node)
        self.clearSelection()
        if item is not None:
            item.setSelected(True)
        self.edited.emit(True)

    def insert_after(self, node_id: str, port: str, key: str, config: dict[str, object], through: str) -> str:
        source = self.nodes[node_id]
        outgoing = [c for c in self.workflow.connections if c.source == node_id and c.source_port == port]
        shifted: set[str] = set()
        for c in outgoing:
            shifted |= {c.target} | self.workflow.downstream(c.target)
        step = self.workflow.add(key, source.node.x + CARD_WIDTH + STEP_GAP, source.node.y, config)
        for target_id in shifted:
            item = self.nodes.get(target_id)
            if item is not None and item.node.x > source.node.x:
                item.setPos(item.pos() + QPointF(CARD_WIDTH + STEP_GAP, 0.0))
        for c in outgoing:
            self.workflow.disconnect(c)
            self.workflow.connect(Connection(step.id, through, c.target, c.target_port), False)
        self.workflow.connect(Connection(node_id, port, step.id, "in"), True)
        self.place(step)
        self.sync_wires()
        self.select_node(step.id)
        self.edited.emit(True)
        return step.id

    def selected_ids(self) -> set[str]:
        return {item.node.id for item in self.selectedItems() if isinstance(item, NodeItem)}

    def select_all(self) -> None:
        for item in self.nodes.values():
            item.setSelected(True)

    def duplicate_selected(self) -> None:
        chosen = self.selected_ids()
        if chosen:
            self.paste(self.workflow.extract(chosen), QPointF(DUPLICATE_OFFSET, DUPLICATE_OFFSET))

    def paste(self, fragment: dict[str, object], offset: QPointF) -> list[str]:
        try:
            added = self.workflow.insert(fragment, offset.x(), offset.y())
        except EngineError as error:
            self.notice.emit(error.message(Level.WARNING))
            return []
        self.clearSelection()
        for node_id in added:
            item = self.place(self.workflow.nodes[node_id])
            if item is not None:
                item.setSelected(True)
        self.sync_wires()
        self.edited.emit(True)
        return added

    def paste_at(self, fragment: dict[str, object], point: QPointF) -> list[str]:
        records = fragment.get("nodes")
        if not isinstance(records, list) or not records:
            return self.paste(fragment, QPointF())
        left = min(float(item.get("x", 0.0)) for item in records)
        top = min(float(item.get("y", 0.0)) for item in records)
        return self.paste(fragment, QPointF(point.x() - left, point.y() - top))

    def contextMenuEvent(self, event) -> None:
        found = next((item for item in self.items(event.scenePos()) if isinstance(item, NodeItem)), None)
        if found is not None and not found.isSelected():
            self.clearSelection()
            found.setSelected(True)
        node_id = found.node.id if found is not None else None
        self.menu_requested.emit(node_id, event.screenPos(), event.scenePos())
        event.accept()

    def sync_wires(self) -> None:
        for wire in self.wires:
            self.removeItem(wire)
        self.wires = []
        for item in self.nodes.values():
            item.wires = []
        for c in self.workflow.connections:
            source = self.nodes.get(c.source)
            target = self.nodes.get(c.target)
            if source is None or target is None:
                continue
            out_port = source.outputs.get(c.source_port)
            in_port = target.inputs.get(c.target_port)
            if out_port is None or in_port is None:
                continue
            wire = WireItem(c, out_port, in_port)
            self.addItem(wire)
            self.wires.append(wire)
            source.wires.append(wire)
            target.wires.append(wire)

    def begin_wire(self, port: PortItem) -> None:
        self.pending_port = port
        self.pending = QGraphicsPathItem()
        pen = QPen(self.theme.color("accent"), 1.5, Qt.PenStyle.DashLine)
        self.pending.setPen(pen)
        self.pending.setZValue(5)
        self.addItem(self.pending)
        self.drag_wire(port.anchor())

    def drag_wire(self, point: QPointF) -> None:
        if self.pending is None or self.pending_port is None:
            return
        start = self.pending_port.anchor()
        self.pending.setPath(curve(point, start) if self.pending_port.incoming else curve(start, point))

    def end_wire(self, point: QPointF) -> None:
        if self.pending is None or self.pending_port is None:
            return
        origin = self.pending_port
        self.removeItem(self.pending)
        self.pending = None
        self.pending_port = None
        area = QRectF(point.x() - 10.0, point.y() - 10.0, 20.0, 20.0)
        target = next(
            (item for item in self.items(area) if isinstance(item, PortItem) and item.incoming != origin.incoming),
            None,
        )
        if target is None:
            return
        out_port, in_port = (target, origin) if origin.incoming else (origin, target)
        connection = Connection(out_port.owner.node.id, out_port.port.name, in_port.owner.node.id, in_port.port.name)
        try:
            self.workflow.connect(connection, exclusive=not in_port.port.multiple)
        except EngineError as error:
            self.notice.emit(error.message(Level.WARNING))
            return
        self.sync_wires()
        self.edited.emit(True)

    def delete_selected(self) -> None:
        selected = self.selectedItems()
        if not selected:
            return
        for item in selected:
            if isinstance(item, WireItem):
                self.workflow.disconnect(item.connection)
        for item in selected:
            if isinstance(item, NodeItem):
                self.workflow.remove(item.node.id)
                self.nodes.pop(item.node.id, None)
                self.removeItem(item)
        self.sync_wires()
        self.edited.emit(True)

    def on_selection(self) -> None:
        chosen = [item for item in self.selectedItems() if isinstance(item, NodeItem)]
        self.node_selected.emit(chosen[0].node.id if len(chosen) == 1 else None)

    def select_node(self, node_id: str) -> None:
        item = self.nodes.get(node_id)
        if item is None:
            return
        self.clearSelection()
        item.setSelected(True)
        for view in self.views():
            view.ensureVisible(item, 60, 60)

    def refresh_node(self, node_id: str) -> None:
        item = self.nodes.get(node_id)
        if item is not None:
            item.update()

    def show_results(self, result: RunResult | None) -> None:
        failed = result.failed_nodes() if result is not None else set()
        for node_id, item in self.nodes.items():
            frames = result.frames.get(node_id) if result is not None else None
            if node_id in failed:
                item.set_status("", True)
            elif frames:
                reused = REUSED if node_id in result.reused else ""
                item.set_status(row_counts(frames, item.tool) + reused, False)
            else:
                item.set_status("", False)


class CanvasView(QGraphicsView):
    def __init__(self, scene: CanvasScene) -> None:
        super().__init__(scene)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setAcceptDrops(True)
        self.panning: QPointF | None = None
        self.pressed_at: QPointF | None = None
        self.pan_button = Qt.MouseButton.NoButton
        self.zoom_target = 1.0
        self.zoom = QVariantAnimation(self)
        self.zoom.setDuration(ZOOM_MS)
        self.zoom.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.zoom.valueChanged.connect(self.zoom_to)
        self.centerOn(0.0, 0.0)

    def canvas(self) -> CanvasScene:
        return self.scene()

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        theme = self.canvas().theme
        painter.fillRect(rect, theme.color("canvas"))
        if self.transform().m11() < 0.5:
            return
        painter.setPen(QPen(theme.color("canvas_dot"), 1.5))
        left = int(rect.left()) - int(rect.left()) % GRID
        top = int(rect.top()) - int(rect.top()) % GRID
        dots = QPolygonF(
            [
                QPointF(x, y)
                for x in range(left, int(rect.right()) + GRID, GRID)
                for y in range(top, int(rect.bottom()) + GRID, GRID)
            ]
        )
        painter.drawPoints(dots)

    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:
        if self.canvas().nodes:
            return
        painter.save()
        painter.resetTransform()
        painter.setFont(ui_font(10.0))
        painter.setPen(self.canvas().theme.color("text_faint"))
        painter.drawText(self.viewport().rect(), Qt.AlignmentFlag.AlignCenter, EMPTY_HINT)
        painter.restore()

    def wheelEvent(self, event) -> None:
        if not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            super().wheelEvent(event)
            return
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        current = self.transform().m11()
        start = self.zoom_target if self.zoom.state() == QVariantAnimation.State.Running else current
        low, high = ZOOM_RANGE
        target = max(low, min(high, start * factor))
        self.zoom_target = target
        self.zoom.stop()
        self.zoom.setStartValue(current)
        self.zoom.setEndValue(target)
        self.zoom.start()
        event.accept()

    def zoom_to(self, value: float) -> None:
        step = value / self.transform().m11()
        self.scale(step, step)

    def empty_at(self, event) -> bool:
        return self.itemAt(event.position().toPoint()) is None

    def mousePressEvent(self, event) -> None:
        button = event.button()
        left = button == Qt.MouseButton.LeftButton
        if button == Qt.MouseButton.MiddleButton or (left and self.empty_at(event) and not event.modifiers() & SELECT_MODIFIERS):
            self.panning = event.position()
            self.pressed_at = event.position()
            self.pan_button = button
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if left and self.empty_at(event):
            self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self.panning is not None:
            delta = event.position() - self.panning
            self.panning = event.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(delta.y()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self.panning is not None and event.button() == self.pan_button:
            clicked = self.pressed_at is not None and (event.position() - self.pressed_at).manhattanLength() <= CLICK_SLOP
            if clicked and self.pan_button == Qt.MouseButton.LeftButton:
                self.canvas().clearSelection()
            self.panning = None
            self.pressed_at = None
            self.pan_button = Qt.MouseButton.NoButton
            self.viewport().unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat(TOOL_MIME):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasFormat(TOOL_MIME):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event) -> None:
        if not event.mimeData().hasFormat(TOOL_MIME):
            super().dropEvent(event)
            return
        key = bytes(event.mimeData().data(TOOL_MIME)).decode("utf-8")
        self.canvas().add_node(key, self.mapToScene(event.position().toPoint()))
        event.acceptProposedAction()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.canvas().delete_selected()
            return
        super().keyPressEvent(event)

    def center_point(self) -> QPointF:
        return self.mapToScene(self.viewport().rect().center())

    def fit(self) -> None:
        bounds = self.canvas().itemsBoundingRect()
        self.zoom.stop()
        self.resetTransform()
        if bounds.isEmpty():
            self.centerOn(0.0, 0.0)
            return
        padded = bounds.adjusted(-FIT_MARGIN, -FIT_MARGIN, FIT_MARGIN, FIT_MARGIN)
        viewport = self.viewport().rect()
        low, high = FIT_RANGE
        scale = max(low, min(high, viewport.width() / padded.width(), viewport.height() / padded.height()))
        self.scale(scale, scale)
        visible_width = viewport.width() / scale
        visible_height = viewport.height() / scale
        x = bounds.center().x() if padded.width() <= visible_width else padded.left() + visible_width / 2.0
        y = bounds.center().y() if padded.height() <= visible_height else padded.top() + visible_height / 2.0
        self.centerOn(x, y)
