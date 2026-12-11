# docs/ui/messages_panel.md
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHeaderView, QTreeWidget, QTreeWidgetItem

from workflow.engine.messages import Level, Message
from workflow.ui.theme import Theme

LEVEL_COLORS: dict[Level, str] = {Level.INFO: "text_muted", Level.WARNING: "warning", Level.ERROR: "danger"}


class MessagesPanel(QTreeWidget):
    message_activated = Signal(object)

    def __init__(self, theme: Theme) -> None:
        super().__init__()
        self.theme = theme
        self.messages: list[Message] = []
        self.labels: dict[str, str] = {}
        self.setHeaderLabels(["Level", "Tool", "Message"])
        self.setRootIsDecorated(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.itemDoubleClicked.connect(self.on_activated)

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.fill()

    def set_messages(self, messages: list[Message], labels: dict[str, str]) -> None:
        self.messages = messages
        self.labels = labels
        self.fill()

    def clear_messages(self) -> None:
        self.messages = []
        self.clear()

    def fill(self) -> None:
        self.clear()
        for message in self.messages:
            item = QTreeWidgetItem([message.level.value.capitalize(), self.labels.get(message.node or "", ""), message.render()])
            item.setForeground(0, self.theme.color(LEVEL_COLORS[message.level]))
            item.setData(0, Qt.ItemDataRole.UserRole, message.node)
            self.addTopLevelItem(item)
        self.resizeColumnToContents(0)
        self.resizeColumnToContents(1)

    def on_activated(self, item: QTreeWidgetItem, column: int) -> None:
        node = item.data(0, Qt.ItemDataRole.UserRole)
        if node:
            self.message_activated.emit(node)
