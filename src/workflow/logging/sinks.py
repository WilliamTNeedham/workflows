# docs/logging/sinks.md
import os
import sys
from pathlib import Path
from typing import TextIO

from workflow.logging.logger import Sink
from workflow.logging.records import Level, Record

APP_FOLDER = "Workflow"
LOGS = "logs"
ORDER: dict[Level, int] = {Level.DEBUG: 0, Level.INFO: 1, Level.WARNING: 2, Level.ERROR: 3, Level.CRITICAL: 4}


def log_folder() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_STATE_HOME")
    root = Path(base) if base else Path.home() / ".local" / "state"
    return root / APP_FOLDER / LOGS


def file_sink(folder: Path) -> Sink:
    def write(record: Record) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / (record.at.astimezone().strftime("%Y-%m-%d") + ".log")
        with target.open("a", encoding="utf-8") as handle:
            handle.write(record.line() + "\n")

    write.__name__ = "file_sink"
    return write


def stream_sink(stream: TextIO | None = None, least: Level = Level.INFO) -> Sink:
    def write(record: Record) -> None:
        if ORDER[record.level] < ORDER[least]:
            return
        target = stream if stream is not None else (sys.stderr if ORDER[record.level] >= ORDER[Level.WARNING] else sys.stdout)
        target.write(record.line() + "\n")
        target.flush()

    write.__name__ = "stream_sink"
    return write
