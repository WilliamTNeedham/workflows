# docs/logging/logger.md
import sys
from collections.abc import Callable
from dataclasses import dataclass, replace

from workflow.logging.records import Failure, Level, Record

Sink = Callable[[Record], None]


@dataclass(frozen=True, slots=True)
class Logger:
    sinks: tuple[Sink, ...] = ()
    run: str = ""
    workflow: str = ""

    def bind(self, run: str = "", workflow: str = "") -> "Logger":
        return replace(self, run=run or self.run, workflow=workflow or self.workflow)

    def emit(self, record: Record) -> None:
        if not self.sinks:
            return
        if self.run or self.workflow:
            record = replace(record, run=record.run or self.run, workflow=record.workflow or self.workflow)
        broken: list[tuple[Sink, BaseException]] = []
        for sink in self.sinks:
            try:
                sink(record)
            except Exception as error:
                broken.append((sink, error))
        for sink, error in broken:
            notice = Record(Level.ERROR, "sink_failed", getattr(sink, "__name__", type(sink).__name__), failure=Failure.of(error))
            for other in self.sinks:
                if other is sink:
                    continue
                try:
                    other(notice)
                except Exception:
                    print(notice.line(), file=sys.__stderr__)

    def log(self, level: Level, event: str, text: str = "", **fields: object) -> None:
        self.emit(Record(level, event, text, **fields))

    def debug(self, text: str, **detail: object) -> None:
        self.log(Level.DEBUG, "message", text, detail=detail)

    def info(self, text: str, **detail: object) -> None:
        self.log(Level.INFO, "message", text, detail=detail)

    def warning(self, text: str, **detail: object) -> None:
        self.log(Level.WARNING, "message", text, detail=detail)

    def error(self, text: str, **detail: object) -> None:
        self.log(Level.ERROR, "message", text, detail=detail)

    def exception(self, error: BaseException, event: str = "exception", level: Level = Level.ERROR, **fields: object) -> None:
        self.emit(Record(level, event, fields.pop("text", ""), failure=Failure.of(error), **fields))


SILENT = Logger()
