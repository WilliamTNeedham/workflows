# Popup placement (`ui/popup.py`)

Qt keeps its own menus on screen, but not frames shown with the `Popup` window flag. Workflow's column menu and value popup are such frames. `place_popup` puts them where they fit, so a menu opened from the Data panel at the bottom of the screen never runs under the taskbar.

## `place_popup(widget, point, above=0)`

Sizes and moves `widget` (not yet shown) to open at `point`, a global position just below its anchor. `above` is the anchor's height, so the popup can open above the anchor instead of covering it.

1. The size is the widget's current size, at least its minimum size hint, and at most the screen's available area (the screen under `point`, without the taskbar).
2. Horizontally it starts at `point.x()` and shifts left as far as needed to stay on screen.
3. If it fits below `point`, it opens there.
4. Otherwise, if it fits above the anchor, it opens above the anchor (the usual case for the Data panel's column headers).
5. Otherwise it takes the larger of the space below and the space above, shrinks to that height (the checklist and the actions area inside get shorter), and stays fully on screen.

The height never exceeds the screen's available height. This is why the column menu's parts have small minimum heights: its minimum size hint stays well under a short screen's height, so the popup is never taller than the screen and never cut off.

`screen_area(point)` is the available geometry of the screen under `point`, or of the primary screen.

Used by [ColumnMenu.show_at](column_menu.md#showing) and the "Choose values…" popup in [condition_widgets.md](condition_widgets.md).
