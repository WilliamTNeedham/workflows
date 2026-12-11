# The registry as JSON (`webui/registry_json.py`)

`registry_json()` builds the reply of the `registry` slot once (it is cached) from the engine: the shape is described in [bridge.md](bridge.md#registry).

| Function | Output |
|---|---|
| `port_json`, `setting_json`, `tool_json` | One port, setting (recursively for table columns) or tool. `labels` is only set when the setting declares labels; `minimum` is `null` when the setting declares none; `initial` is `Setting.initial()`, so the frontend fills new nodes exactly as the engine does. |
| `function_json` | The formula functions sorted by name, with `maximum` `null` for "any number". |
| `operator_json`, `conditions_json` | The Conditions catalogue from `workflow.tools.conditions`: `joins`, `operators` (`key`, `label`, `date_label`, `families`, `arity`, `value_family`, `negative`), `defaults` per family and the `blank` condition row. |
| `registry_json` | `categories`, `tools`, `types` (`common`, `more`, `choices`, `labels`, `kinds`: type name to icon kind), `conditions`, `type_icons` and `functions`. |
| `icon_text(name)` | The text of an SVG in `src/workflow/assets/icons`, read once. |

Tool icons and the per-type icons (`type_<kind>.svg`, one per kind in `frames.TYPE_KINDS`) travel as SVG text, so the frontend needs no copy of them. Icons use `currentColor` so the page tints them.
