# Properties (`web/src/components/properties.tsx`)

Shows the single selected tool and lets the user edit it.

- **Header**: the category tile, the tool's label and its summary.
- **Name box**: the node's label; empty means the tool's label. It is focused and selected when a rename is requested from the canvas (`state.renaming`). Edits go through `controller.editNode`.
- **Settings**: the [settings form](../editors/settings-form.md), one [editor](../editors/setting-editor.md) per setting kind for every setting whose `visible_when` matches.
- With several tools selected it shows the count; with none, a hint.

Every edit commits to the document (and so to undo history); a change to a node's config clears the run result and refreshes the preview after 350 ms (`PREVIEW_DELAY` in the controller).
