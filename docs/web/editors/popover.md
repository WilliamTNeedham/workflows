# Popover (`web/src/editors/popover.tsx`)

The one floating surface of the editors, menus, dialogs' selects and the data panel. It uses the browser's native Popover API (`popover="manual"`), so it is in the top layer and appears above an open `<dialog>`.

- `anchor`: an element ref or a `Spot` (a rectangle, for the data grid's header cells and clicks).
- `placement`: `below` the anchor (default) or `right` of it (submenus). It is placed with `position: fixed`, flipped above or to the left when it does not fit, and clamped to the window (`MARGIN` 8).
- `matchWidth`: at least as wide as the anchor.
- `onClose`: called on Escape, on a press outside, and when the window is resized. A module-level stack makes Escape close only the topmost popover.
- `grab`: `panel` moves focus into the popover when it opens; `none` leaves it where it is (a combo box keeps its text focus). On closing, focus returns to the anchor.
- `label`, `role`: its accessible name and role (`dialog` by default, `menu` and `listbox` for lists).
