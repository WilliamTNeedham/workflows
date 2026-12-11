# docs/engine/cache.md
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field

import polars as pl

from workflow.engine.messages import EngineError
from workflow.engine.tool import Context, Registry
from workflow.engine.workflow import Workflow

Frames = Mapping[str, pl.DataFrame]
KEY_BYTES = 16


@dataclass(frozen=True, slots=True)
class Cache:
    entries: Mapping[str, Frames] = field(default_factory=dict)

    def get(self, key: str | None) -> Frames | None:
        return self.entries.get(key) if key is not None else None

    def __len__(self) -> int:
        return len(self.entries)

    def updated(self, live: set[str], fresh: Mapping[str, Frames]) -> "Cache":
        kept = {key: frames for key, frames in self.entries.items() if key in live and key not in fresh}
        kept.update(fresh)
        return Cache(kept)


EMPTY = Cache()


def node_keys(workflow: Workflow, registry: Registry, context: Context) -> dict[str, str]:
    try:
        order = workflow.order()
    except EngineError:
        return {}
    keys: dict[str, str] = {}
    for node_id in order:
        node = workflow.nodes[node_id]
        tool = registry.get(node.tool)
        incoming = workflow.incoming(node_id)
        if tool is None or any(c.source not in keys for c in incoming):
            continue
        config = tool.configure(node.config)
        try:
            state = tool.fingerprint(config, context)
        except Exception:
            continue
        sources = [(c.target_port, keys[c.source], c.source_port) for c in incoming]
        text = json.dumps((node.tool, config, state, sources), sort_keys=True, default=str)
        keys[node_id] = hashlib.blake2b(text.encode("utf-8"), digest_size=KEY_BYTES).hexdigest()
    return keys
