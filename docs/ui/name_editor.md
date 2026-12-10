# Name editor (`ui/name_editor.py`)

`NameEditor(parent, text)` is the small inline text box for renaming in place. Only the data grid's header uses it, to rename columns ([preview_header.md](preview_header.md)). Tools are renamed in the Name box of the Properties panel ([config_panel.md](config_panel.md)), not on the canvas, where an in-card editor got in the way of dragging.

- `open()` selects all the text, shows the box and focuses it.
- Enter, or clicking elsewhere (focus out), emits `committed(text)` with the text trimmed, then removes the box.
- Escape removes the box without emitting.
- `finished` is set once it has committed or been cancelled, so the focus-out that follows Enter doesn't commit twice.

The owner positions it with `setGeometry` over the text it replaces, and decides what an unchanged or empty name means.
