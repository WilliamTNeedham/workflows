# docs/ui/popup.md
from PySide6.QtCore import QPoint, QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget


def screen_area(point: QPoint) -> QRect:
    screen = QGuiApplication.screenAt(point) or QGuiApplication.primaryScreen()
    return screen.availableGeometry()


def place_popup(widget: QWidget, point: QPoint, above: int = 0) -> None:
    area = screen_area(point)
    wanted = widget.size().expandedTo(widget.minimumSizeHint())
    width = min(wanted.width(), area.width())
    height = min(wanted.height(), area.height())
    x = max(area.left(), min(point.x(), area.right() + 1 - width))
    y = point.y()
    if y + height > area.bottom() + 1:
        flipped = point.y() - above - height
        if flipped >= area.top():
            y = flipped
        else:
            room_below = area.bottom() + 1 - point.y()
            room_above = point.y() - above - area.top()
            if room_below >= room_above:
                height = max(room_below, widget.minimumSizeHint().height())
            else:
                height = max(room_above, widget.minimumSizeHint().height())
                y = point.y() - above - height
            height = min(height, area.height())
            y = max(area.top(), min(y, area.bottom() + 1 - height))
    widget.resize(width, height)
    widget.move(x, y)
