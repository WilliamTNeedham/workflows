# Node settings (`web/src/node-config.ts`)

Pure helpers over a node's `config` and the registry's settings. They are used by the [settings form](editors/settings-form.md), the [table editor](editors/table-editor.md) and the [column actions](column-actions.md).

- `resolvedConfig(node, tool)`: every setting's value, the node's own where it set one, else the registry's `initial`.
- `holds(condition, config)`: whether a `[key, value]` condition matches, where `value` is one accepted value or a list of them; no condition holds.
- `visible(setting, config)`: whether both the setting's `visible_when` and its `also_when` hold for the config.
- `NodeChange`: `{label?, config?}`; `config` is merged over the node's own config, a key set to `undefined` is removed.
- `updateNode(workflow, id, change)`: a new workflow with that node replaced. Nothing else is copied; the other nodes keep their identity.
- `blankRow(columns)`: a new table row with each column's `initial`.
- `textOf(value)`, `rowsOf(value)`: a config value read as text, or as a list of table rows, whatever its stored shape.
