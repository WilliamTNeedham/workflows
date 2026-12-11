# docs/ui/frame_model.md
import json
from enum import StrEnum

import polars as pl
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPersistentModelIndex, Qt

from workflow.ui.theme import Theme, type_icon_name

NULL_TEXT = "null"
DISPLAY_DIGITS = 9
JSON_LIMIT = 200
TIP_LIMIT = 1200
JSON_STARTS: tuple[str, ...] = ("{", "[")
JSON_SCAN_ROWS = 1000
JSON_SAMPLE = 20
ELLIPSIS = "…"
NEWLINE = chr(10)

Index = QModelIndex | QPersistentModelIndex


class Nested(StrEnum):
    RECORD = "record"
    LIST = "list"
    JSON = "json"


def looks_like_json(series: pl.Series) -> bool:
    texts = series.head(JSON_SCAN_ROWS).drop_nulls().str.strip_chars().to_list()
    sample = [text for text in texts if text][:JSON_SAMPLE]
    return bool(sample) and all(text.startswith(JSON_STARTS) for text in sample)


def nested_kind(series: pl.Series) -> Nested | None:
    dtype = series.dtype
    if isinstance(dtype, pl.Struct):
        return Nested.RECORD
    if isinstance(dtype, pl.List | pl.Array):
        return Nested.LIST
    if dtype == pl.String and looks_like_json(series):
        return Nested.JSON
    return None


def shortened(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + ELLIPSIS


def compact_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def pretty_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, default=str, indent=2)


class FrameModel(QAbstractTableModel):
    def __init__(self, theme: Theme) -> None:
        super().__init__()
        self.theme = theme
        self.frame = pl.DataFrame()
        self.columns: list[pl.Series] = []
        self.numeric: list[bool] = []
        self.nested: list[Nested | None] = []

    def set_theme(self, theme: Theme) -> None:
        self.beginResetModel()
        self.theme = theme
        self.endResetModel()

    def set_frame(self, frame: pl.DataFrame) -> None:
        self.beginResetModel()
        self.frame = frame
        self.columns = frame.get_columns()
        self.numeric = [series.dtype.is_numeric() for series in self.columns]
        self.nested = [nested_kind(series) for series in self.columns]
        self.endResetModel()

    def name(self, section: int) -> str:
        return self.columns[section].name

    def dtype(self, section: int) -> pl.DataType:
        return self.columns[section].dtype

    def expand_kind(self, section: int) -> Nested | None:
        return self.nested[section] if 0 <= section < len(self.nested) else None

    def cell(self, column: int, row: int) -> object:
        series = self.columns[column]
        if self.nested[column] in (Nested.RECORD, Nested.LIST):
            return series.slice(row, 1).to_list()[0]
        return series[row]

    def json_text(self, column: int, row: int) -> str | None:
        value = self.cell(column, row)
        if value is None:
            return None
        if self.nested[column] is Nested.JSON:
            return str(value).replace(NEWLINE, " ")
        return compact_json(value)

    def json_tip(self, column: int, row: int) -> str | None:
        value = self.cell(column, row)
        if value is None:
            return None
        if self.nested[column] is Nested.JSON:
            try:
                return shortened(pretty_json(json.loads(str(value))), TIP_LIMIT)
            except ValueError:
                return shortened(str(value), TIP_LIMIT)
        return shortened(pretty_json(value), TIP_LIMIT)

    def rowCount(self, parent: Index = QModelIndex()) -> int:
        return 0 if parent.isValid() else self.frame.height

    def columnCount(self, parent: Index = QModelIndex()) -> int:
        return 0 if parent.isValid() else self.frame.width

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid():
            return None
        column = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if self.nested[column] is not None:
                text = self.json_text(column, index.row())
                return NULL_TEXT if text is None else shortened(text, JSON_LIMIT)
            value = self.columns[column][index.row()]
            if value is None:
                return NULL_TEXT
            if isinstance(value, float):
                return str(round(value, DISPLAY_DIGITS))
            return str(value)
        if role == Qt.ItemDataRole.ForegroundRole:
            if self.columns[column][index.row()] is None:
                return self.theme.color("null_text")
            return self.theme.color("text_muted") if self.nested[column] is not None else None
        if role == Qt.ItemDataRole.ToolTipRole and self.nested[column] is not None:
            return self.json_tip(column, index.row())
        if role == Qt.ItemDataRole.TextAlignmentRole and self.numeric[column]:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if orientation == Qt.Orientation.Vertical:
            return section + 1 if role == Qt.ItemDataRole.DisplayRole else None
        if role == Qt.ItemDataRole.DisplayRole:
            return self.columns[section].name
        if role == Qt.ItemDataRole.DecorationRole:
            return self.theme.icon(type_icon_name(self.columns[section].dtype), "icon_muted")
        if role == Qt.ItemDataRole.ToolTipRole:
            return self.columns[section].name + " · " + str(self.columns[section].dtype)
        return None
