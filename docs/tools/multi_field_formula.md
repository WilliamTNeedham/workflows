# Formula for Each Column (`tools/multi_field_formula.py`, key `multi_field_formula`)

Applies one [formula](../formula/README.md) to several fields. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Fields | (none) | Required. |
| Expression | (none) | Required. `[_CurrentField_]` stands for each ticked field in turn, e.g. `Round([_CurrentField_] * 1.2, 2)` or `Trim(Upper([_CurrentField_]))`. Other fields can be used as usual. |
| Result type | (keep) | Optional type for the results, with the same friendly names as in [Formula](formula.md). |
| Output | Replace the fields | Or Add new fields. |
| New field prefix / New field suffix | (empty) / `_new` | Add mode: the result for `price` goes to `<prefix>price<suffix>`, e.g. `price_new`. |

`[_CurrentField_]` is replaced by the field written with `field_reference`, so names containing `]` work.

Every result is computed from the input values, so replacing `a` doesn't change what `[a]` means for `b`'s result.

The expression is checked once with `[_CurrentField_]` as a field, so a mistake is reported at its real position. The editor in the Properties panel accepts `[_CurrentField_]` and lists it under Insert field. This uses the setting's `extra_fields` (see [settings.md](../engine/settings.md)).

Errors: `missing_setting`, `missing_column`, and the `formula_*` codes.
