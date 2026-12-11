# Workflow model (`engine/workflow.py`)

## Types

- **`Node`**: `id` (`"n1"`, `"n2"`, …), `tool` (a registry key such as `"filter"`), canvas position `x`/`y`, `config` (a plain JSON-able dict owned by the node), and `note` (the user's label; empty means "use the tool's name").
- **`Connection`** (frozen): `source`, `source_port`, `target`, `target_port`. Ports are named by the tool's `Port.name`.
- **`Workflow`**: `name`, `nodes` (dict, in insertion order), `connections` (list).

## Editing

| Method | Behaviour |
|---|---|
| `add(tool, x, y, config)` | Creates a node with the next free id (`next_id()` = highest `nN` + 1). |
| `remove(node_id)` | Removes the node and every connection touching it. |
| `connect(connection, exclusive)` | Rejects self-links and unknown nodes (`invalid_connection`), and links that would close a loop (`cycle`). With `exclusive=True` it first drops whatever was wired into that same input port. The UI passes `exclusive = not port.multiple`. Adding an existing connection does nothing. |
| `disconnect(connection)` | Removes it if present. |
| `incoming` / `outgoing` | Connections into or out of a node. |
| `upstream` / `downstream` | Every node reachable backwards or forwards. |
| `order()` | Topological order (Kahn's algorithm, stable in node insertion order). Raises `cycle`. |
| `copy()` | A deep copy. Runs use copies, so the document is never shared with the worker thread. |
| `extract(ids) -> fragment` | A deep-copied fragment of the given nodes and the wires between them (wires to other nodes are left out). |
| `insert(fragment, dx, dy) -> new ids` | Adds a fragment's nodes with fresh ids, moved by `dx`/`dy`, and its wires between them. Takes ownership of the fragment's data. Raises `bad_fragment` for anything that isn't a fragment. |

The workflow does not validate port names against tools. That knowledge belongs to the registry. The executor reports a connection to a missing port as an unconnected input.

## File format (`.flow`)

UTF-8 JSON, indented for readable diffs:

```json
{
  "format": "workflow.workflow",
  "version": 1,
  "name": "sales_by_region",
  "nodes": [
    {"id": "n1", "tool": "input", "x": 0.0, "y": 0.0, "note": "Orders",
     "config": {"path": "data/orders.csv"}}
  ],
  "connections": [
    {"from": "n1", "from_port": "out", "to": "n2", "to_port": "in"}
  ]
}
```

## Fragments

Copy and paste move **fragments**: the same node and connection records as a `.flow` file, under their own format name and without a workflow name.

```json
{"format": "workflow.fragment", "version": 1, "nodes": [...], "connections": [...]}
```

`is_fragment(data)` checks the format. The module's `node_record` / `node_from_record` and `connection_record` / `connection_from_record` convert single records, for both files and fragments. A pasted Read File path stays as written, so a relative path resolves against the folder of the workflow it is pasted into.

`load` raises `EngineError("not_a_workflow", path=…)` when the file can't be read, isn't JSON, or lacks `"format": "workflow.workflow"`. Settings missing from a node's `config` take the tool's defaults when it runs, so older files keep working when tools gain settings.
