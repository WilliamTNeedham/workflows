# Messages panel (`ui/messages_panel.py`)

`MessagesPanel(theme)` is a `QTreeWidget` with the columns Level, Tool and Message, listing the messages of the last run. The main window shows it in the **Messages** dock, tabbed with Data ([main_window.md](main_window.md#panels)). Like Data, the dock's title bar has no name, only ✕: the name is on the tab.

- `set_messages(messages, labels)` fills the list, one row per `Message`. `labels` maps node ids to the names shown in the Tool column. The level is coloured by the theme: `text_muted` for info, `warning`, `danger` for errors. `Message.render()` is the text.
- `clear_messages()` empties it. The main window calls it when another workflow is loaded.
- `set_theme(theme)` refills the list with the new colours.
- Double-clicking a row that names a node emits `message_activated(node_id)`. The main window selects that tool on the canvas.
