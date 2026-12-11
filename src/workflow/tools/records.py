# docs/tools/records.md
import io
import json

import polars as pl

from workflow.engine.messages import EngineError

MISSING = object()
VALUE_FIELD = "value"
REASON = "error: "


def dig(value: object, path: str) -> object:
    for part in path.split("."):
        part = part.strip()
        if not part:
            continue
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return MISSING
    return value


def records_of(found: object) -> list[object]:
    if isinstance(found, list):
        items = found
    elif found is None:
        items = []
    else:
        items = [found]
    return [item if isinstance(item, dict) else {VALUE_FIELD: item} for item in items]


def to_frame(records: list[object], source: str) -> pl.DataFrame:
    if not records:
        return pl.DataFrame()
    lines = "\n".join(json.dumps(record) for record in records)
    try:
        return pl.read_ndjson(io.BytesIO(lines.encode("utf-8")), infer_schema_length=None)
    except Exception as error:
        text = str(error).splitlines()
        reason = next((line[len(REASON):] for line in text if line.startswith(REASON)), text[0] if text else "")
        raise EngineError("bad_json", field=source, text=reason) from error
