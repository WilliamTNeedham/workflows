# docs/engine/workflow.md
import copy
import json
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from workflow.engine.messages import EngineError

FORMAT = "workflow.workflow"
FRAGMENT = "workflow.fragment"
VERSION = 1


@dataclass(slots=True)
class Node:
    id: str
    tool: str
    x: float = 0.0
    y: float = 0.0
    config: dict[str, object] = field(default_factory=dict)
    note: str = ""


@dataclass(frozen=True, slots=True)
class Connection:
    source: str
    source_port: str
    target: str
    target_port: str


@dataclass(slots=True)
class Workflow:
    name: str = "Untitled"
    nodes: dict[str, Node] = field(default_factory=dict)
    connections: list[Connection] = field(default_factory=list)

    def next_id(self) -> str:
        highest = 0
        for key in self.nodes:
            if key[:1] == "n" and key[1:].isdigit():
                highest = max(highest, int(key[1:]))
        return "n" + str(highest + 1)

    def add(self, tool: str, x: float = 0.0, y: float = 0.0, config: dict[str, object] | None = None) -> Node:
        node = Node(self.next_id(), tool, x, y, config if config is not None else {})
        self.nodes[node.id] = node
        return node

    def remove(self, node_id: str) -> None:
        self.nodes.pop(node_id, None)
        self.connections = [c for c in self.connections if c.source != node_id and c.target != node_id]

    def connect(self, connection: Connection, exclusive: bool) -> None:
        if (
            connection.source == connection.target
            or connection.source not in self.nodes
            or connection.target not in self.nodes
        ):
            raise EngineError("invalid_connection")
        if connection in self.connections:
            return
        if self.reaches(connection.target, connection.source):
            raise EngineError("cycle")
        if exclusive:
            self.connections = [
                c
                for c in self.connections
                if not (c.target == connection.target and c.target_port == connection.target_port)
            ]
        self.connections.append(connection)

    def disconnect(self, connection: Connection) -> None:
        if connection in self.connections:
            self.connections.remove(connection)

    def incoming(self, node_id: str) -> list[Connection]:
        return [c for c in self.connections if c.target == node_id]

    def outgoing(self, node_id: str) -> list[Connection]:
        return [c for c in self.connections if c.source == node_id]

    def reaches(self, start: str, goal: str) -> bool:
        return start == goal or goal in self.downstream(start)

    def downstream(self, node_id: str) -> set[str]:
        return self._walk(node_id, forward=True)

    def upstream(self, node_id: str) -> set[str]:
        return self._walk(node_id, forward=False)

    def _walk(self, node_id: str, forward: bool) -> set[str]:
        seen: set[str] = set()
        pending = [node_id]
        while pending:
            current = pending.pop()
            for c in self.connections:
                origin, neighbour = (c.source, c.target) if forward else (c.target, c.source)
                if origin == current and neighbour not in seen:
                    seen.add(neighbour)
                    pending.append(neighbour)
        return seen

    def order(self) -> list[str]:
        waiting = {node_id: 0 for node_id in self.nodes}
        for c in self.connections:
            waiting[c.target] += 1
        ready = deque(node_id for node_id, count in waiting.items() if count == 0)
        ordered: list[str] = []
        while ready:
            current = ready.popleft()
            ordered.append(current)
            for c in self.outgoing(current):
                waiting[c.target] -= 1
                if waiting[c.target] == 0:
                    ready.append(c.target)
        if len(ordered) != len(self.nodes):
            raise EngineError("cycle")
        return ordered

    def copy(self) -> "Workflow":
        return copy.deepcopy(self)

    def to_dict(self) -> dict[str, object]:
        return {
            "format": FORMAT,
            "version": VERSION,
            "name": self.name,
            "nodes": [node_record(n) for n in self.nodes.values()],
            "connections": [connection_record(c) for c in self.connections],
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Workflow":
        workflow = cls(name=str(data.get("name", "Untitled")))
        for item in data.get("nodes", []):
            node = node_from_record(item)
            workflow.nodes[node.id] = node
        for item in data.get("connections", []):
            workflow.connections.append(connection_from_record(item))
        return workflow

    def extract(self, ids: set[str]) -> dict[str, object]:
        return copy.deepcopy(
            {
                "format": FRAGMENT,
                "version": VERSION,
                "nodes": [node_record(n) for n in self.nodes.values() if n.id in ids],
                "connections": [
                    connection_record(c) for c in self.connections if c.source in ids and c.target in ids
                ],
            }
        )

    def insert(self, fragment: dict[str, object], dx: float, dy: float) -> list[str]:
        if not is_fragment(fragment):
            raise EngineError("bad_fragment")
        mapping: dict[str, str] = {}
        for item in fragment.get("nodes", []):
            original = node_from_record(item)
            node = self.add(original.tool, original.x + dx, original.y + dy, original.config)
            node.note = original.note
            mapping[original.id] = node.id
        for item in fragment.get("connections", []):
            c = connection_from_record(item)
            if c.source in mapping and c.target in mapping:
                self.connections.append(Connection(mapping[c.source], c.source_port, mapping[c.target], c.target_port))
        return list(mapping.values())

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Workflow":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise EngineError("not_a_workflow", path=path) from error
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            raise EngineError("not_a_workflow", path=path)
        return cls.from_dict(data)


def node_record(node: Node) -> dict[str, object]:
    return {"id": node.id, "tool": node.tool, "x": node.x, "y": node.y, "note": node.note, "config": node.config}


def node_from_record(item: dict[str, object]) -> Node:
    return Node(
        item["id"],
        item["tool"],
        float(item.get("x", 0.0)),
        float(item.get("y", 0.0)),
        dict(item.get("config", {})),
        str(item.get("note", "")),
    )


def connection_record(c: Connection) -> dict[str, str]:
    return {"from": c.source, "from_port": c.source_port, "to": c.target, "to_port": c.target_port}


def connection_from_record(item: dict[str, object]) -> Connection:
    return Connection(item["from"], item["from_port"], item["to"], item["to_port"])


def is_fragment(data: object) -> bool:
    return isinstance(data, dict) and data.get("format") == FRAGMENT and isinstance(data.get("nodes"), list)
