# Condition widgets (`ui/condition_widgets.py`)

Shared editors for one [condition row](../tools/conditions.md), used by the [conditions editor](conditions_editor.md) in the Properties panel and by the [Filter rows dialog](filter_dialog.md).

## `ValueRow(row, kind, loader, suggestions=None, optional=False, lists=True)`

An operator drop-down above the value editors that operator needs. It edits `row` (the condition dict) in place and emits `changed()` after every edit.

- The operator list comes from the column's family (`kind`), with date wording such as "is after" for dates. `lists=False` leaves out the list operators. `optional=True` adds an empty first choice, which means "no condition" (the dialog's second row).
- An operator that doesn't apply to `kind` falls back to the first choice.
- Editors by arity:
  - none (`is null`, `is true`, …): no editor.
  - one: an editable drop-down holding `suggestions` (sample values), starting at the beginning of the text, with a placeholder for the type (`Enter a number`, `YYYY-MM-DD`, `Number of days` for "in the last N days").
  - two (`between`): two drop-downs with "and" between them, writing `value` and `value2`.
  - list (`is one of`): a button showing the first three chosen values and "+N" for the rest. It opens a `ValuePopup` with the values from `loader()`.

`loader` is a function returning `(values, truncated)`, called only when the popup opens, so distinct values are read on demand. `None` disables the popup.

## `ValuePopup`

A popup frame holding a [ValueList](value_list.md) with OK and Cancel. It opens under its button, or above it near the bottom of the screen ([popup.md](popup.md)). OK passes the ticked values to its `done` callback, which stores them in `row["values"]`.

## Helpers

- `choosable(kind, lists)`: the operators a row can offer.
- `summary(values)`: the button text for a list operator ("Choose values…" when empty).
- `NO_OPERATOR`: the empty operator key used by optional rows.
