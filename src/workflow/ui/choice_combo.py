# docs/ui/choice_combo.md
from collections.abc import Callable

from PySide6.QtWidgets import QComboBox

from workflow.engine.settings import Setting


def choice_combo(setting: Setting, value: object, store: Callable[[str], None]) -> QComboBox:
    combo = QComboBox()
    for choice in setting.choices:
        combo.addItem(setting.choice_label(choice), choice)
    current = str(value or "")
    if combo.findData(current) < 0 and current:
        combo.addItem(current, current)
    combo.setCurrentIndex(max(combo.findData(current), 0))
    combo.currentIndexChanged.connect(lambda index: store(str(combo.itemData(index))))
    return combo
