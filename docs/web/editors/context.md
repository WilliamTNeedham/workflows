# Editor context (`web/src/editors/context.ts`)

What the [settings editors](setting-editor.md) need from the app, handed down by [`SettingsForm`](settings-form.md) so no editor reaches into the store.

`EditorApi`: the `node`, its `tool`, the resolved `config` and `loaded` (whether the input schemas have arrived); the registry's `types`, `conditions` and `functions`; and the operations: `set(key, value)`, `columnsFor(port)`, `schemaFor(port)`, `values(port, column)` (distinct values of an input column, from `start_distinct_values`), `validate(expression, columns, rowReferences)` (the expression check), `pick(setting, current)` (the host's file dialog) and `suggestions(key)` (the tool state's suggestions for a setting, empty when there are none). `useEditor()` reads it.
