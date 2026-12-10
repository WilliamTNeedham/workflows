# docs/spark/patterns.md
import re

CHRONO = re.compile(r"%(?:\.3f|\.6f|\.9f|\.f|3f|6f|9f|-?[A-Za-z%])")
JAVA: dict[str, str] = {
    "%Y": "yyyy",
    "%y": "yy",
    "%m": "MM",
    "%-m": "M",
    "%d": "dd",
    "%-d": "d",
    "%e": "d",
    "%H": "HH",
    "%-H": "H",
    "%I": "hh",
    "%-I": "h",
    "%M": "mm",
    "%S": "ss",
    "%f": "SSSSSS",
    "%.f": ".SSSSSS",
    "%3f": "SSS",
    "%.3f": ".SSS",
    "%6f": "SSSSSS",
    "%.6f": ".SSSSSS",
    "%9f": "SSSSSSSSS",
    "%.9f": ".SSSSSSSSS",
    "%p": "a",
    "%P": "a",
    "%B": "MMMM",
    "%b": "MMM",
    "%h": "MMM",
    "%A": "EEEE",
    "%a": "EEE",
    "%j": "DDD",
    "%Z": "z",
    "%z": "XX",
    "%:z": "XXX",
    "%F": "yyyy-MM-dd",
    "%T": "HH:mm:ss",
    "%R": "HH:mm",
    "%D": "MM/dd/yy",
    "%%": "%",
}
LETTERS = re.compile(r"[A-Za-z']+")


def quoted(text: str) -> str:
    return LETTERS.sub(lambda found: "'" + found.group().replace("'", "''") + "'", text)


def java(chrono: str) -> str:
    out: list[str] = []
    last = 0
    for found in CHRONO.finditer(chrono):
        out.append(quoted(chrono[last : found.start()]))
        out.append(JAVA.get(found.group(), quoted(found.group())))
        last = found.end()
    out.append(quoted(chrono[last:]))
    return "".join(out)
