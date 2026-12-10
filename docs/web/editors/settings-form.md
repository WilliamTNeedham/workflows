# Settings form (`web/src/editors/settings-form.tsx`)

The body of the Properties panel for one node. It lists the tool's settings that are `visible` for the current config, each as a [setting editor](setting-editor.md), and provides the [context](context.md).

- **Input schemas**: `start_input_schemas` is asked on mount and again 350 ms after any change to the connections or an upstream node's config, guarded by a sequence number and an own key, so a stale answer is dropped. `loaded` is false until the first answer for the node.
- **Tool state** (`useToolState`): for a `dynamic` tool, `start_tool_state` is asked 250 ms after the config changes, with the same sequence guard. Its `values` are laid over the config only to decide which settings are `visible` (so Read File shows the Excel options for an `.xlsx` path); its `choices` feed `suggestions`.
- **Distinct values** (`values`) are fetched with `start_distinct_values` for the port's upstream, cached per column until the schemas change.
- **Edits** go through `controller.editNode`; a config change commits to history and refreshes the preview after 350 ms.

## Styles

`editors.css` holds the styles of all the editors, popovers, menus and dialog forms, only with theme tokens.
