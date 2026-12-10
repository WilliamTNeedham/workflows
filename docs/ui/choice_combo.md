# Choice drop-down (`ui/choice_combo.py`)

`choice_combo(setting, value, store)` builds the `QComboBox` for a `CHOICE` setting ([settings.md](../engine/settings.md)). The Properties panel ([config_panel.md](config_panel.md)) and the table editor ([table_editor.md](table_editor.md)) both use it.

- One item per `setting.choices` entry. The visible text is `setting.choice_label(choice)`: the entry in the setting's `labels` when there is one, otherwise the choice itself. The item's data is always the choice, which is what is stored. So the Formula tool's Type drop-down reads *Decimal number* but stores `Float64`, and the empty choice reads *Keep as is*.
- A `value` that is not among the choices (an old file, for instance) is added as one more item under its own text, so it is neither lost nor silently replaced.
- The current item is the one whose data equals `value`, or the first item.
- Changing the selection calls `store(choice)` with the stored key, never the label.
