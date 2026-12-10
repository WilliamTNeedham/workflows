# docs/ui/theme.md
import json
import re
from functools import cache
from pathlib import Path

import polars as pl
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer

ASSETS: Path = Path(__file__).resolve().parent.parent / "assets"
THEME_NAMES: tuple[str, ...] = ("light", "dark")
DEFAULT_THEME = "light"
ICON_PIXELS = 96
ICON_URL = (ASSETS / "icons").as_posix()
TOKEN = re.compile(r"@([a-z_]+)")
UI_FAMILIES: tuple[str, ...] = ("Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", "Arial")
UI_POINTS = 9.0
TILE_ALPHA = 34
TILE_RADIUS = 0.28
TILE_ICON = 0.6
TEMPORAL_ICONS: dict[object, str] = {
    pl.Date: "type_date.svg",
    pl.Datetime: "type_datetime.svg",
    pl.Time: "type_time.svg",
    pl.Duration: "type_duration.svg",
    pl.Boolean: "type_bool.svg",
}
CATEGORY_TONES: dict[str, str] = {
    "Input & Output": "cat_in_out",
    "Rows": "cat_rows",
    "Columns": "cat_columns",
    "Clean Up": "cat_clean",
    "Combine": "cat_combine",
    "Group & Pivot": "cat_group",
    "JSON": "cat_json",
}

PALETTE_ROLES: tuple[tuple[QPalette.ColorRole, str], ...] = (
    (QPalette.ColorRole.Window, "bg"),
    (QPalette.ColorRole.WindowText, "text"),
    (QPalette.ColorRole.Base, "input"),
    (QPalette.ColorRole.AlternateBase, "alt_row"),
    (QPalette.ColorRole.Text, "text"),
    (QPalette.ColorRole.Button, "panel"),
    (QPalette.ColorRole.ButtonText, "text"),
    (QPalette.ColorRole.Highlight, "accent"),
    (QPalette.ColorRole.HighlightedText, "accent_fg"),
    (QPalette.ColorRole.ToolTipBase, "panel"),
    (QPalette.ColorRole.ToolTipText, "text"),
    (QPalette.ColorRole.PlaceholderText, "text_faint"),
    (QPalette.ColorRole.Link, "accent"),
    (QPalette.ColorRole.Mid, "border_strong"),
    (QPalette.ColorRole.Midlight, "border"),
    (QPalette.ColorRole.Dark, "border_strong"),
    (QPalette.ColorRole.Light, "panel"),
)


@cache
def template() -> str:
    return (ASSETS / "style.qss").read_text(encoding="utf-8")


@cache
def svg_source(name: str) -> str:
    return (ASSETS / "icons" / name).read_text(encoding="utf-8")


def render_icon(source: str, tone: str) -> QIcon:
    renderer = QSvgRenderer(QByteArray(source.replace("currentColor", tone).encode("utf-8")))
    pixmap = QPixmap(ICON_PIXELS, ICON_PIXELS)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0.0, 0.0, ICON_PIXELS, ICON_PIXELS))
    painter.end()
    return QIcon(pixmap)


def ui_font(points: float = UI_POINTS, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setFamilies(list(UI_FAMILIES))
    font.setPointSizeF(points)
    font.setWeight(weight)
    return font


def type_icon_name(dtype: pl.DataType) -> str:
    base = dtype.base_type()
    if base == pl.String or base == pl.Enum:
        return "type_text.svg"
    if base == pl.Categorical:
        return "type_category.svg"
    if base == pl.Struct:
        return "type_record.svg"
    if base == pl.List or base == pl.Array:
        return "type_list.svg"
    if dtype.is_integer():
        return "type_integer.svg"
    if base == pl.Decimal:
        return "type_fixed.svg"
    if dtype.is_numeric():
        return "type_decimal.svg"
    return TEMPORAL_ICONS.get(base, "type_other.svg")


class Theme:
    def __init__(self, name: str, colors: dict[str, str]) -> None:
        self.name = name
        self.label = colors.get("label", name)
        self.colors = colors
        self.stylesheet = TOKEN.sub(self.token, template())
        self.icons: dict[tuple[str, str], QIcon] = {}

    def token(self, match: re.Match) -> str:
        key = match.group(1)
        return ICON_URL if key == "icons" else self.colors[key]

    def color(self, key: str) -> QColor:
        return QColor(self.colors[key])

    def icon(self, name: str, tone: str = "icon") -> QIcon:
        key = (name, tone)
        found = self.icons.get(key)
        if found is None:
            found = render_icon(svg_source(name), self.colors[tone])
            self.icons[key] = found
        return found

    def palette(self) -> QPalette:
        palette = QPalette()
        for role, key in PALETTE_ROLES:
            palette.setColor(role, self.color(key))
        palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, self.color("text_faint"))
        palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, self.color("text_faint"))
        palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, self.color("text_faint"))
        return palette


def category_tone(category: str) -> str:
    return CATEGORY_TONES.get(category, "accent")


def paint_tile(painter: QPainter, rect: QRectF, theme: Theme, icon: str, category: str) -> None:
    tone = category_tone(category)
    fill = theme.color(tone)
    fill.setAlpha(TILE_ALPHA)
    radius = rect.width() * TILE_RADIUS
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(fill)
    painter.drawRoundedRect(rect, radius, radius)
    side = rect.width() * TILE_ICON
    inner = QRectF(rect.center().x() - side / 2, rect.center().y() - side / 2, side, side)
    theme.icon(icon, tone).paint(painter, inner.toRect())
    painter.restore()


def tile_pixmap(theme: Theme, icon: str, category: str, size: int, ratio: float) -> QPixmap:
    pixmap = QPixmap(int(size * ratio), int(size * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    paint_tile(painter, QRectF(0.0, 0.0, size, size), theme, icon, category)
    painter.end()
    return pixmap


@cache
def load_theme(name: str) -> Theme:
    if name not in THEME_NAMES:
        name = DEFAULT_THEME
    path = ASSETS / "themes" / (name + ".json")
    return Theme(name, json.loads(path.read_text(encoding="utf-8")))
