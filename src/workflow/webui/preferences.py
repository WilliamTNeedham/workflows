# docs/webui/preferences.md
import json

from PySide6.QtCore import QSettings

from workflow.webui.protocol import Payload

THEME_KEY = "theme"
LAYOUT_KEY = "layout"
FOLDER_KEY = "folder"
THEMES: tuple[str, ...] = ("light", "dark")
DEFAULT_THEME = "light"


class Preferences:
    def __init__(self, settings: QSettings) -> None:
        self.settings = settings

    def theme(self) -> str:
        saved = str(self.settings.value(THEME_KEY, DEFAULT_THEME))
        return saved if saved in THEMES else DEFAULT_THEME

    def layout(self) -> object:
        text = self.settings.value(LAYOUT_KEY)
        if not isinstance(text, str):
            return None
        try:
            return json.loads(text)
        except ValueError:
            return None

    def folder(self) -> str:
        return str(self.settings.value(FOLDER_KEY, ""))

    def remember_folder(self, folder: str) -> None:
        self.settings.setValue(FOLDER_KEY, folder)

    def read(self) -> Payload:
        return {"theme": self.theme(), "layout": self.layout()}

    def write(self, theme: str | None, layout: object | None, replace_layout: bool) -> None:
        if theme in THEMES:
            self.settings.setValue(THEME_KEY, theme)
        if replace_layout:
            self.settings.setValue(LAYOUT_KEY, json.dumps(layout))
        self.settings.sync()
