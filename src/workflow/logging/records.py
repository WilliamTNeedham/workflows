# docs/logging/records.md
import json
import traceback
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class Level(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass(frozen=True, slots=True)
class Failure:
    kind: str
    text: str
    trace: tuple[str, ...] = ()

    @classmethod
    def of(cls, error: BaseException) -> "Failure":
        lines = traceback.format_exception(type(error), error, error.__traceback__)
        return cls(type(error).__name__, str(error), tuple(line.rstrip("\n") for line in lines))

    def data(self) -> dict[str, object]:
        return {"kind": self.kind, "text": self.text, "trace": list(self.trace)}


@dataclass(frozen=True, slots=True)
class Record:
    level: Level
    event: str
    text: str = ""
    run: str = ""
    workflow: str = ""
    node: str = ""
    step: str = ""
    tool: str = ""
    rows: int | None = None
    seconds: float | None = None
    detail: dict[str, object] = field(default_factory=dict)
    failure: Failure | None = None
    at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def line(self) -> str:
        parts = [self.at.astimezone().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3], self.level.upper().ljust(8), self.event]
        if self.run:
            parts.append("run " + self.run[:8])
        if self.step or self.node:
            parts.append("[" + " ".join(part for part in (self.node, self.step) if part) + "]")
        if self.text:
            parts.append(self.text)
        if self.rows is not None:
            parts.append("{:,} rows".format(self.rows))
        if self.seconds is not None:
            parts.append("{:.3f}s".format(self.seconds))
        if self.failure is not None:
            parts.append(self.failure.kind + ": " + self.failure.text)
        if self.detail:
            parts.append(json.dumps(self.detail, default=str, ensure_ascii=False))
        shown = "  ".join(parts)
        if self.failure is not None and self.failure.trace:
            shown += "\n" + "\n".join("    " + line for line in self.failure.trace)
        return shown

    def data(self) -> dict[str, object]:
        return {
            "at": self.at.isoformat(),
            "level": self.level.value,
            "event": self.event,
            "text": self.text,
            "run": self.run,
            "workflow": self.workflow,
            "node": self.node,
            "step": self.step,
            "tool": self.tool,
            "rows": self.rows,
            "seconds": self.seconds,
            "detail": self.detail,
            "failure": self.failure.data() if self.failure is not None else None,
        }
