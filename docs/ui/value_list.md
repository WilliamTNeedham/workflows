# Value checklist (`ui/value_list.py`)

`ValueList` is the searchable checklist of a column's distinct values, used in the [column menu](column_menu.md) and in the "Choose values…" popup of [condition_widgets.md](condition_widgets.md).

- The list (a `Checklist`, a `QListWidget` whose size hint is 256 × 150) is at least 96 px tall and grows with the popup it sits in.
- A search box above the list hides values that don't contain the text (case ignored).
- The first item, **(Select all)**, is tri-state. Checking or unchecking it applies to the values the search leaves visible, so you can search for `north` and tick only those. Its own state follows the values: checked, unchecked or partly checked.
- Null shows as **(null)** and an empty string as **(blank)**.
- "List may be incomplete." appears when the value list was cut off at the limit (see `distinct_values` in [executor.md](../engine/executor.md)).

| Method | Does |
|---|---|
| `set_values(values, checked, truncated)` | Fills the list. Values are kept as text (`None` stays `None`). `checked` is the set to tick, or `None` to tick everything. |
| `checked()`, `unchecked()` | The ticked and unticked values, hidden ones included. |

Signal: `changed()` after any tick.

Helpers: `as_text(value)` (text, or `None` for null) and `display(value)` (the label shown for a value).
