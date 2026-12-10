# Filter Rows (`tools/filter.py`, key `filter`)

Splits rows by a condition. Input → **True**, **False**.

| Setting | Key | Notes |
|---|---|---|
| Filter with | `mode` | `Conditions` (default) or `Expression`. |
| Keep rows where | `conditions` | Shown in Conditions mode. A list of [condition rows](conditions.md), built in the designer's [conditions editor](../ui/conditions_editor.md), e.g. `status equals shipped And quantity is greater than 5`. |
| Condition | `expression` | Shown in Expression mode. A [formula](../formula/README.md) such as `[status] = 'shipped' AND [quantity] > 5`. |

The setting that isn't in use keeps its value, so switching modes back and forth loses nothing.

Rows where the condition is null (for example because a compared field is null) go to **False**, so the two outputs always add up to the input. An empty expression, or a conditions list where no row names a field, raises `missing_setting`. Condition errors are listed in [conditions.md](conditions.md).

## Older files

Files saved before the Conditions mode existed have an `expression` and no `mode`. `configure` sees that and opens them in Expression mode, so they keep working unchanged.

## From the data grid

Filters chosen from a column header in the designer's Data panel add conditions here (see [main_window.md](../ui/main_window.md#column-actions)).
