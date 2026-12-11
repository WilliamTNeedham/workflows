# docs/logging/hooks.md
import atexit
import faulthandler
import logging
import os
import signal
import sys
import threading
import warnings
from pathlib import Path
from types import TracebackType
from typing import TextIO

from workflow.logging.logger import Logger
from workflow.logging.records import Failure, Level, Record

CRASH_PREFIX = "crash-"
CRASH_SUFFIX = ".txt"
STOP_SIGNALS: tuple[str, ...] = ("SIGTERM", "SIGBREAK")
LIBRARY_LEVELS: dict[int, Level] = {logging.WARNING: Level.WARNING, logging.ERROR: Level.ERROR, logging.CRITICAL: Level.CRITICAL}


class LibraryHandler(logging.Handler):
    def __init__(self, logger: Logger) -> None:
        super().__init__(logging.WARNING)
        self.logger = logger

    def emit(self, record: logging.LogRecord) -> None:
        level = LIBRARY_LEVELS.get(record.levelno, Level.ERROR if record.levelno > logging.ERROR else Level.WARNING)
        failure = None
        if record.exc_info and record.exc_info[1] is not None:
            failure = Failure.of(record.exc_info[1])
        self.logger.emit(Record(level, "library", record.getMessage(), detail={"logger": record.name}, failure=failure))


def report_past_sessions(logger: Logger, folder: Path) -> None:
    for leftover in sorted(folder.glob(CRASH_PREFIX + "*" + CRASH_SUFFIX)):
        try:
            text = leftover.read_text(encoding="utf-8", errors="replace").strip()
            leftover.unlink()
        except OSError:
            continue
        pid = leftover.stem.removeprefix(CRASH_PREFIX)
        logger.log(
            Level.CRITICAL,
            "session_died",
            "An earlier session did not shut down cleanly" + (": the process crashed." if text else "."),
            detail={"pid": pid, "fault": text},
        )


def watch_crashes(logger: Logger, folder: Path) -> TextIO:
    folder.mkdir(parents=True, exist_ok=True)
    report_past_sessions(logger, folder)
    target = folder / (CRASH_PREFIX + str(os.getpid()) + CRASH_SUFFIX)
    handle = target.open("w", encoding="utf-8")
    faulthandler.enable(handle, all_threads=True)

    def clean() -> None:
        faulthandler.disable()
        handle.close()
        target.unlink(missing_ok=True)

    atexit.register(clean)
    return handle


def catch_everything(logger: Logger, folder: Path) -> TextIO:
    previous_hook = sys.excepthook
    previous_thread_hook = threading.excepthook
    previous_unraisable = sys.unraisablehook

    def uncaught(kind: type[BaseException], error: BaseException, trace: TracebackType | None) -> None:
        level = Level.WARNING if isinstance(error, KeyboardInterrupt) else Level.CRITICAL
        logger.exception(error.with_traceback(trace), "uncaught", level)
        previous_hook(kind, error, trace)

    def uncaught_in_thread(arguments: threading.ExceptHookArgs) -> None:
        if arguments.exc_value is not None:
            name = arguments.thread.name if arguments.thread is not None else ""
            logger.exception(arguments.exc_value.with_traceback(arguments.exc_traceback), "thread_uncaught", Level.CRITICAL, detail={"thread": name})
        previous_thread_hook(arguments)

    def unraisable(arguments: "sys.UnraisableHookArgs") -> None:
        detail = {"object": repr(arguments.object), "message": arguments.err_msg or ""}
        if arguments.exc_value is not None:
            logger.exception(arguments.exc_value, "unraisable", Level.ERROR, detail=detail)
        else:
            logger.log(Level.ERROR, "unraisable", detail=detail)
        previous_unraisable(arguments)

    def warned(message: Warning | str, category: type[Warning], filename: str, lineno: int, file: TextIO | None = None, line: str | None = None) -> None:
        logger.log(Level.WARNING, "python_warning", str(message), detail={"category": category.__name__, "file": filename, "line": lineno})

    def stopped() -> None:
        logger.log(Level.INFO, "stopped", "The process is exiting.")

    def stop_signal(number: int, frame: object) -> None:
        logger.log(Level.WARNING, "signal", signal.Signals(number).name, detail={"signal": number})
        signal.signal(number, signal.SIG_DFL)
        signal.raise_signal(number)

    sys.excepthook = uncaught
    threading.excepthook = uncaught_in_thread
    sys.unraisablehook = unraisable
    warnings.showwarning = warned
    logging.getLogger().addHandler(LibraryHandler(logger))
    if threading.current_thread() is threading.main_thread():
        for name in STOP_SIGNALS:
            number = getattr(signal, name, None)
            if number is not None:
                signal.signal(number, stop_signal)
    handle = watch_crashes(logger, folder)
    atexit.register(stopped)
    logger.log(Level.INFO, "started", "The process started.", detail={"pid": os.getpid(), "python": sys.version.split()[0], "argv": sys.argv})
    return handle
