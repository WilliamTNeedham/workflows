# docs/tools/fields.md
import polars as pl

from workflow.engine.messages import EngineError
from workflow.tools.conditions import Family, family

TEXT = "Text"
NUMBERS = "Numbers"
DATES = "Dates and times"
FLAGS = "True/False"
OTHER = "Records, lists and other"
GROUPS: dict[str, Family] = {
    TEXT: Family.TEXT,
    NUMBERS: Family.NUMBER,
    DATES: Family.DATE,
    FLAGS: Family.BOOLEAN,
    OTHER: Family.OTHER,
}
GROUP_CHOICES: tuple[str, ...] = tuple(GROUPS)


def of_group(schema: pl.Schema, group: str) -> list[str]:
    wanted = GROUPS.get(group)
    return [name for name, dtype in schema.items() if family(dtype) is wanted]


def ensure_new(schema: pl.Schema, name: str) -> None:
    if name in schema:
        raise EngineError("duplicate_field", field=name)


def ensure_unique(names: list[str]) -> None:
    seen: set[str] = set()
    for name in names:
        if name in seen:
            raise EngineError("duplicate_field", field=name)
        seen.add(name)
