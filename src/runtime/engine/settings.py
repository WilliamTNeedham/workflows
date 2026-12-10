# docs/engine/settings.md
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class Kind(StrEnum):
    TEXT = "text"
    MULTILINE = "multiline"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    CHOICE = "choice"
    FILE_OPEN = "file_open"
    FILE_SAVE = "file_save"
    COLUMN = "column"
    COLUMNS = "columns"
    EXPRESSION = "expression"
    TABLE = "table"
    CONDITIONS = "conditions"


LIST_KINDS: frozenset[Kind] = frozenset({Kind.COLUMNS, Kind.TABLE, Kind.CONDITIONS})

Condition = tuple[str, str | bool | tuple[str, ...]]


def holds(condition: Condition | None, config: dict[str, object]) -> bool:
    if condition is None:
        return True
    key, expected = condition
    found = config.get(key)
    return found in expected if isinstance(expected, tuple) else found == expected


@dataclass(frozen=True, slots=True)
class Setting:
    key: str
    label: str
    kind: Kind
    default: object = None
    choices: tuple[str, ...] = ()
    port: str = ""
    columns: tuple["Setting", ...] = ()
    file_filter: str = ""
    minimum: int = -2_000_000_000
    visible_when: Condition | None = None
    extra_fields: tuple[str, ...] = ()
    row_references: bool = False
    labels: Mapping[str, str] | None = None
    also_when: Condition | None = None
    suggest: bool = False
    secret: bool = False

    def choice_label(self, choice: str) -> str:
        return self.labels.get(choice, choice) if self.labels else choice

    def visible(self, config: dict[str, object]) -> bool:
        return holds(self.visible_when, config) and holds(self.also_when, config)

    def initial(self) -> object:
        if self.kind in LIST_KINDS:
            return []
        return self.default

    def blank_row(self) -> dict[str, object]:
        return {column.key: column.initial() for column in self.columns}
