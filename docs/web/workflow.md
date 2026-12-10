# Workflow helpers (`web/src/workflow.ts`)

Pure functions over the immutable workflow JSON; each returns a new workflow (or the same one when nothing changed).

`indexTools(registry)`, `emptyWorkflow(name)`, `nodeById`, `titleOf(node, tool)` (the node's note, else the tool's label), `nextId` (`n` plus the highest number plus one, like the engine), `initialConfig(tool)` (each setting's `initial`), `addNode`, `moveNodes`, `incoming`, `downstream(workflow, id)` (ids reachable by following wires forward).

`insertAfter(workflow, nodeId, port, key, config, through, name)` adds a step right after a node's output port (port of `CanvasScene.insert_after`): the new node sits one card width plus `STEP_GAP` to the right of the source, takes `name` as its note, gets `nodeId.port -> step.in`, and every wire that left that port now leaves the step's `through` port instead. The targets of those wires and everything downstream of them that lies right of the source move right by the same distance, so the new card has room. Returns `{workflow, id}` (the same workflow and `""` when the node does not exist).

**Connections** mirror `Workflow.connect` in the engine, because the bridge has no slot for them: `connect(workflow, connection, exclusive)` returns `{ok: true, workflow}` or `{ok: false, failure}` with `invalid_connection` (same node, or an unknown one) or `cycle` (`wouldLoop`: the target already reaches the source); already existing connections are accepted unchanged, and `exclusive` (an input port that does not accept several wires) first drops the wire already on that input. `disconnect`, `sameConnection`, `connectionKey` (the id the canvas puts on a wire), `removeNodes(workflow, ids)` (the tools and every wire touching them) and `leftTop(nodes)`.

Paste ids and fragment wiring are **not** here: they go through the bridge (`fragment_extract`, `fragment_insert`).

`freeSpot(workflow, x, y)`: the nearest spot at or below `(x, y)` where a card would not cover another one (used when a tool is added from the palette without a drop point).
