# Context menu (`web/src/components/context-menu.tsx`)

A popup menu opened at a point (right-click, or below a card's `⋯` button). UiWork's `Menu` only opens from its own button, so this is in-house (a UiWork gap).

`ContextMenu({x, y, label, rows, onClose})`; a `MenuRow` is `{label, icon?, hint?, disabled?, separatorBefore?, run}`. It is drawn in a portal on `document.body` with `position: fixed`, nudged so it stays inside the window, and takes the focus. Rows are `menuitem`s of a `menu`: the arrow keys, Home and End move between enabled rows, Enter or Space runs one, Escape and Tab close. A click on a row closes the menu and then runs it. A press outside, a wheel turn, a window resize or blur also close it. A disabled row is shown dimmed and does nothing. Colours, radius and shadow are the same theme tokens UiWork's menu uses (`panel`, `line-strong`, `radius`, `shadow-popover`).
