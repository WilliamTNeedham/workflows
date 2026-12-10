# Value row (`web/src/editors/value-row.tsx`)

One condition's operator and values, used in the conditions editor and the Filter rows dialog.

- `ValueRow({fields, kind, onChange, catalog, load, suggestions, optional, lists, label})`: a [Select Columns](select.md) of operators for the type family (`choosable`, labelled by `labelOf`, with date wording for dates), and, by the operator's arity, nothing, one [Select Columns](select.md) for the value, two for a range, or a "one of" summary button that opens a [value checklist](value-list.md) popup (loaded through `load`). `optional` adds a "None" operator for a second condition; `lists` allows or refuses "one of".
- `ValueFields` is the part of a `Condition` it edits: `operator`, `value`, `value2`, `values`.
- `summary(values)` is the button text: "Choose values…" when empty, else the first values joined and a "+n" for the rest.
