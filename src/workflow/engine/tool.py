# docs/engine/tool.md
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.settings import Setting


@dataclass(frozen=True, slots=True)
class Port:
    name: str
    label: str
    multiple: bool = False
    optional: bool = False

    @property
    def mark(self) -> str:
        return self.label[:1].upper()


@dataclass(frozen=True, slots=True)
class Context:
    base_dir: Path

    def resolve(self, path: str) -> Path:
        candidate = Path(path).expanduser()
        if candidate.is_absolute():
            return candidate
        return self.base_dir / candidate


class Inputs:
    def __init__(self, frames: dict[str, list[pl.LazyFrame]]) -> None:
        self._frames = frames

    def one(self, port: str) -> pl.LazyFrame:
        return self._frames[port][0]

    def many(self, port: str) -> list[pl.LazyFrame]:
        return self._frames.get(port, [])

    def has(self, port: str) -> bool:
        return bool(self._frames.get(port))


@dataclass(frozen=True, slots=True)
class State:
    values: dict[str, object] = field(default_factory=dict)
    choices: dict[str, list[str]] = field(default_factory=dict)


Config = dict[str, object]
Outputs = dict[str, pl.LazyFrame]


class Tool:
    key: ClassVar[str]
    label: ClassVar[str]
    category: ClassVar[str]
    icon: ClassVar[str]
    summary: ClassVar[str]
    inputs: ClassVar[tuple[Port, ...]] = ()
    outputs: ClassVar[tuple[Port, ...]] = ()
    settings: ClassVar[tuple[Setting, ...]] = ()
    sink_port: ClassVar[str | None] = None
    dynamic: ClassVar[bool] = False

    @classmethod
    def configure(cls, config: Config) -> Config:
        resolved: Config = {setting.key: setting.initial() for setting in cls.settings}
        resolved.update(config)
        return resolved

    @classmethod
    def build(cls, config: Config, inputs: Inputs, context: Context) -> Outputs:
        raise NotImplementedError

    @classmethod
    def sink(cls, config: Config, frame: pl.DataFrame, context: Context) -> dict[str, object]:
        return {}

    @classmethod
    def state(cls, config: Config, context: Context) -> State:
        return State()

    @classmethod
    def fingerprint(cls, config: Config, context: Context) -> object:
        return None

    @classmethod
    def setting(cls, key: str) -> Setting:
        return next(setting for setting in cls.settings if setting.key == key)

    @classmethod
    def require(cls, config: Config, key: str) -> str:
        value = config.get(key)
        if isinstance(value, str):
            value = value.strip()
        if not value:
            raise EngineError("missing_setting", setting=cls.setting(key).label)
        return value

    @classmethod
    def input_port(cls, name: str) -> Port | None:
        return next((port for port in cls.inputs if port.name == name), None)

    @classmethod
    def output_port(cls, name: str) -> Port | None:
        return next((port for port in cls.outputs if port.name == name), None)


Registry = Mapping[str, type[Tool]]


def column_names(frame: pl.LazyFrame) -> list[str]:
    return frame.collect_schema().names()


def require_columns(frame: pl.LazyFrame, names: Iterable[str]) -> None:
    present = set(column_names(frame))
    for name in names:
        if name not in present:
            raise EngineError("missing_column", column=name)
