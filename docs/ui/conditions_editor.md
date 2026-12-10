# Conditions editor (`ui/conditions_editor.py`)

`ConditionsEditor(rows, schema, values_for, theme)` is the editor for `CONDITIONS` settings (Filter's "Keep rows where"). It works like Power Query's advanced filter: a stack of condition cards and an **Add condition** link.

```
┌──────────────────────────────────┐
│ Where   [ status            ▾ ] ✕│
│ [ equals                     ▾ ] │
│ [ shipped                    ▾ ] │
└──────────────────────────────────┘
┌──────────────────────────────────┐
│ [And▾]  [ quantity          ▾ ] ✕│
│ [ is greater than            ▾ ] │
│ [ 5                          ▾ ] │
└──────────────────────────────────┘
+ Add condition
```

It edits `rows`, the list stored in `node.config`, in place and emits `edited()` after every change, which refreshes the live preview.

- `schema` is the input's `{field: dtype}` from [config_panel.md](config_panel.md). It sets the field list and the operators each field offers.
- `values_for(field)` returns `(values, truncated)` for a field of the input. It is called only when a "Choose values…" popup opens.
- An empty list gets one blank row, so there is always a card to fill in. Removing the last card leaves a blank one.

## `ConditionCard`

One row's card:

- The first card says **Where**. The others have an And/Or drop-down that writes `join`.
- The field drop-down lists the input's fields, with "Choose a field…" while the row has none. A field that is no longer in the input is kept at the top of the list, so it is never lost silently. With no input connected, the field box is editable text.
- The ✕ button removes the row (by identity, so equal rows are told apart).
- Below them, a [ValueRow](condition_widgets.md) for the operator and values. It appears once a field is chosen.

Choosing another field clears the chosen list values and rebuilds the cards (`retyped`), because the operators and value editors depend on the field's type. An operator that doesn't apply to the new type is reset to that type's default.
