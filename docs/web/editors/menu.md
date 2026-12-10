# Menus (`web/src/editors/menu.tsx`)

A cascading menu: UiWork's `Menu` has no submenus and opens only from its own button.

- `MenuEntry`: an item (`label`, `onSelect`, optional icon `svg`, `disabled`, `current` mark, `detail` text), a submenu (`label`, `items`) or a separator. Build them with `item`, `submenu` and `SEPARATOR`.
- `MenuList({entries, label, onDone, autoFocus})`: the list. Up and Down move, Right or Enter opens a submenu, Left or Escape closes one, Home and End jump, typing a letter jumps to a matching label; hovering opens a submenu after a short delay. A submenu is a [Popover](popover.md) placed `right`. Choosing an item calls its handler, then `onDone`.
- `MenuPopover({anchor, entries, label, onClose, className})`: a `MenuList` inside a Popover.
- `spotAt(element)`: the rectangle of an element as a `Spot`.
