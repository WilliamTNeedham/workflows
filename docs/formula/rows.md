# Row references (`formula/rows.py`)

Lets a formula read a field from another row, as `[Row-1:Field]` (one row up) or `[Row+2:Field]` (two rows down). Used by [Formula Across Rows](../tools/multi_row_formula.md) and its expression editor.

- The name reaching these functions is already unescaped by the [lexer](lexer.md), so `[Row-1:a]]b]` arrives as `Row-1:a]b` and reads the field `a]b`; write it with `field_reference("Row-1:a]b")`.
- `ROW_REFERENCE` matches `Row`, a signed offset, `:` and the field name. The sign is required.
- `row_reference(name) -> (offset, field) | None` splits such a name. Any other field name gives `None`.
- `row_resolver(columns, groups, missing=no_default) -> Resolve` returns the hook the [compiler](compiler.md#resolving-names) calls for each `[name]`:
  - a row reference becomes `pl.col(field).shift(-offset, fill_value=missing(field))`, partitioned with `.over(groups)` when groups are given;
  - a field that isn't in `columns` raises `formula_unknown_field` (when `columns` is `None`, names aren't checked);
  - any other name returns `None`, so the compiler treats it as a normal field.

`missing(field)` gives the value for rows past either end. `no_default` gives null. Formula Across Rows passes 0 for number fields and `""` for text when it is set to *0 or empty text*.
