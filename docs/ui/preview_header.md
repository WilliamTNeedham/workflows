# Preview header (`ui/preview_header.py`)

`PreviewHeader(theme)` is the column header of the data grid in [results.md](results.md). Each section shows the type icon and field name (from [FrameModel](frame_model.md)) a ▾ chevron at its right edge, and, for record, list and JSON-text columns, an expand icon (⇔, `assets/icons/expand.svg`) just left of the chevron, as in Power Query. The stylesheet gives section text 42 px of right padding so names stop before both icons.

- Clicking the chevron (with a little slack around it) emits `menu_requested(section, global point)`. The point is the section's bottom-left corner, where the [column menu](column_menu.md) opens.
- A press that moves more than 4 px before release is a drag or resize, not a click, so resizing a column never opens the menu.
- Clicking the **expand icon** (`expand_rect`, with the same slack) emits `expand_requested(section, global point)`, at the same corner. It is drawn and clickable only where `expandable(section)` is true: menus are on and the model's `expand_kind(section)` is not `None` ([frame_model.md](frame_model.md#nested-columns)). The results panel decides what opens ([results.md](results.md#expanding-nested-columns)).
- Clicking the **type icon** (the first 26 px of a section, `type_rect`) emits `type_requested(section, global point)` at the same corner.
- **Double-clicking** a section anywhere else calls `start_rename(section)`. That opens a [NameEditor](name_editor.md) over the column name, between the type icon and the chevron, holding the current name. Committing a non-empty, changed name emits `rename_requested(section, name)`. Escape, or committing the same name, does nothing. Only one editor is open at a time (`editor`). Double-clicking an icon or the chevron does nothing extra. On an expandable column the box stops before the expand icon too.
- `set_menus(enabled)` hides the chevrons and expand icons and ignores clicks and double-clicks. The results panel turns menus off for an Output tool's written data, which is an input port and can't take a filter step after it.
- `set_theme(theme)` repaints the icons in the new theme's `icon_muted` tone.
