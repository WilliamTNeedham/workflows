# Components (`web/src/components`)

React components. They read state with `useAppState` and act through `useController` ([store-react](../store-react.md)); none talks to the bridge directly.

| Component | Role | Built on |
|---|---|---|
| [workspace](workspace.md) | The main area: canvas, Properties, and the Data / Messages panel, with splitters. | in-house |
| [canvas](canvas.md) | Pan, zoom, selection, card drag, drop, wires, menus. | in-house (UiWork gap) |
| [wires](wires.md) | The SVG layer: wires, handles and the live preview wire. | in-house |
| [context-menu](context-menu.md) | A popup menu opened at a point. | in-house (UiWork gap) |
| [node-card](node-card.md) | One tool card with its ports. | in-house |
| [tool-tile](tool-tile.md) | The coloured icon square of a tool. | in-house |
| [palette](palette.md) | The searchable, collapsible tool list. | in-house |
| [properties](properties.md) | The selected tool's name and settings, editable. | in-house |
| [data-panel](data-panel.md) | The preview's state line and port picker. | UiWork `Button`, `ButtonGroup` |
| [data-grid](data-grid.md) | The virtualised preview table. | in-house (UiWork gap) |
| [messages-panel](messages-panel.md) | The last run's messages. | in-house |
| [console-panel](console-panel.md) | Everything the app logged, filtered by level. | in-house |
| [header](header.md) | Menus, toolbar, title, theme. | UiWork `Menu`, `Button`, `Tooltip` |
| [splitter](splitter.md) | A draggable, keyboard-operable divider. | in-house (UiWork gap) |
| [notifier](notifier.md) | Turns `state.notice` into a toast. | UiWork `Toast` |
| [glyph](glyph.md) | Inline SVG icons. | in-house |
