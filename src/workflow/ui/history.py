# docs/ui/history.md
import json

from workflow.engine.tool import Registry
from workflow.engine.workflow import Workflow

HISTORY_LIMIT = 200


def snapshot(workflow: Workflow, registry: Registry) -> str:
    data = workflow.to_dict()
    for record in data["nodes"]:
        tool = registry.get(record["tool"])
        if tool is not None:
            record["config"] = tool.configure(record["config"])
    return json.dumps(data, sort_keys=True)


def restore(state: str) -> Workflow:
    return Workflow.from_dict(json.loads(state))


class History:
    def __init__(self, limit: int = HISTORY_LIMIT) -> None:
        self.limit = limit
        self.current = ""
        self.undo_states: list[str] = []
        self.redo_states: list[str] = []

    def reset(self, state: str) -> None:
        self.current = state
        self.undo_states = []
        self.redo_states = []

    def record(self, state: str) -> bool:
        if state == self.current:
            return False
        self.undo_states.append(self.current)
        if len(self.undo_states) > self.limit:
            del self.undo_states[0]
        self.current = state
        self.redo_states = []
        return True

    def undo(self) -> str | None:
        if not self.undo_states:
            return None
        self.redo_states.append(self.current)
        self.current = self.undo_states.pop()
        return self.current

    def redo(self) -> str | None:
        if not self.redo_states:
            return None
        self.undo_states.append(self.current)
        self.current = self.redo_states.pop()
        return self.current

    def can_undo(self) -> bool:
        return bool(self.undo_states)

    def can_redo(self) -> bool:
        return bool(self.redo_states)
