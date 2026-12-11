# docs/webui/protocol.md
import json
from dataclasses import dataclass

from workflow.engine.messages import EngineError, Message

PROTOCOL = 3
APP_NAME = "Workflow"
WORKFLOW_FILTER = "Workflows (*.flow);;All files (*)"
NOTEBOOK_FILTER = "Fabric notebooks (*.ipynb);;All files (*)"
CLIPBOARD_MIME = "application/x-workflow-fragment"

HOST_TEMPLATES: dict[str, str] = {
    "bad_request": "The request is not valid: {text}",
    "run_busy": "A run is already in progress.",
    "no_result": "There is no result for port '{port}' of tool '{node}'; run the workflow first.",
    "unknown_node": "The workflow has no tool '{node}'.",
    "file_write_failed": "Could not write {path}: {text}",
    "clipboard_empty": "The clipboard holds no workflow tools.",
}

Payload = dict[str, object]


@dataclass(frozen=True, slots=True)
class Request:
    data: Payload

    def text(self, key: str, default: str | None = None) -> str | None:
        value = self.data.get(key, default)
        if value is None or isinstance(value, str):
            return value
        raise EngineError("bad_request", text=key + " must be text")

    def required(self, key: str) -> str:
        value = self.text(key)
        if not value:
            raise EngineError("bad_request", text=key + " is required")
        return value

    def number(self, key: str, default: int) -> int:
        value = self.data.get(key, default)
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise EngineError("bad_request", text=key + " must be a number")
        return int(value)

    def flag(self, key: str) -> bool:
        return bool(self.data.get(key, False))

    def list_of_text(self, key: str) -> list[str] | None:
        value = self.data.get(key)
        if value is None:
            return None
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise EngineError("bad_request", text=key + " must be a list of text")
        return value


def decode(text: str) -> Request:
    if not text:
        return Request({})
    try:
        data = json.loads(text)
    except ValueError as error:
        raise EngineError("bad_request", text=str(error)) from error
    if not isinstance(data, dict):
        raise EngineError("bad_request", text="the request must be a JSON object")
    return Request(data)


def encode(payload: Payload) -> str:
    return json.dumps(payload, ensure_ascii=False, default=str, allow_nan=False)


def problem(message: Message) -> Payload:
    template = HOST_TEMPLATES.get(message.code)
    text = template.format_map(message.detail) if template is not None else message.render()
    return {
        "level": message.level.value,
        "code": message.code,
        "node": message.node,
        "detail": json.loads(json.dumps(message.detail, default=str)),
        "text": text,
    }


def ok(**payload: object) -> Payload:
    return {"ok": True, **payload}


def failed(*messages: Message) -> Payload:
    return {"ok": False, "problems": [problem(message) for message in messages]}


def failed_with(error: EngineError) -> Payload:
    return failed(error.message())
