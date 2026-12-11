# Data dialogs (`web/src/data/dialogs.tsx`)

Two UiWork `Dialog`s opened from the column menu.

- `ArgumentDialog`: asks the one argument of a Transform: decimal places (Round) or a separator (Join). OK gives [`argumentText`](../transforms.md).
- `FilterDialog`: "Filter rows" for one column: an operator and value row, an And/Or choice, and an optional second condition. OK is checked by the host's `validate_conditions` slot (the same check as the Qt dialog); the problem appears in the dialog and nothing is applied until it is valid. Then the conditions go to `onApply`.

The dialog theme (`themes.json` `dialog`) is Workflow's: width, panel, title, close button and actions.
