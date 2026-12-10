# Conditions (`tools/conditions.py`)

The Power Query-style condition model used by [Filter Rows](filter.md) in **Conditions** mode, and by the designer's [column menu](../ui/column_menu.md) and [conditions editor](../ui/conditions_editor.md). A condition is a plain dict stored in the workflow file. This module turns a list of them into one Polars expression.

## A condition row

```json
{"join": "And", "field": "status", "operator": "equals", "value": "shipped", "value2": "", "values": []}
```

| Key | Meaning |
|---|---|
| `join` | `And` or `Or`: how this row joins the rows before it. Ignored on the first row. |
| `field` | The column to test. A row with a blank field is skipped. |
| `operator` | An operator key (see below). |
| `value` | The value for one-value operators, kept as typed text. |
| `value2` | The upper bound for `between`. |
| `values` | The chosen values for list operators (`one_of`, `not_one_of`). `null` stands for a null cell. |

`blank_condition(field="", join=AND)` returns a new row with these keys.

## Grouping

AND binds tighter than OR, as in Power Query's advanced filter. Each `Or` row starts a new group. The rows of a group must all hold, and at least one group must hold:

```
a  And b  Or c  And d   →   (a AND b) OR (c AND d)
```

`compile_conditions(rows, schema)` builds `any_horizontal` of `all_horizontal` groups. If every row's field is blank it raises `missing_setting` ("Keep rows where").

## Type families

`family(dtype)` puts each column type in one family, and the family decides which operators are offered.

| Family | Polars types |
|---|---|
| `text` | String, Categorical, Enum |
| `number` | every integer and float type |
| `date` | Date, Datetime, Time |
| `true/false` | Boolean |
| `other` | anything else (lists, structs, binary) |

## Operators

`OPERATORS` lists every operator in menu order. `BY_KEY` maps keys to them. `operators_for(family)` gives the ones that apply to a family. `default_operator(family)` gives `is_true` for true/false and `equals` for everything else.

| Key | Label (date label) | Families | Values |
|---|---|---|---|
| `equals` / `not_equals` | equals / does not equal (is / is not) | all | one |
| `one_of` / `not_one_of` | is one of / is not one of | all | list |
| `begins_with` / `not_begins_with` | begins with / does not begin with | text | one |
| `ends_with` / `not_ends_with` | ends with / does not end with | text | one |
| `contains` / `not_contains` | contains / does not contain | text | one |
| `greater` | is greater than (is after) | number, date | one |
| `greater_equal` | is greater than or equal to (is on or after) | number, date | one |
| `less` | is less than (is before) | number, date | one |
| `less_equal` | is less than or equal to (is on or before) | number, date | one |
| `between` | is between | number, date | two (inclusive) |
| `in_last_days` | is in the last N days | date | one number: the days back from today, today included |
| `is_true` / `is_false` | is true / is false | true/false | none |
| `is_empty` / `is_not_empty` | is empty / is not empty (null or `""`) | text | none |
| `is_null` / `is_not_null` | is null / is not null | all | none |

An `Operator` has a `key`, a `label`, the `families` it applies to, an `Arity` (`none`, `one`, `two`, `list`) and a `build(column, values)` function. `negative` operators reuse their positive twin's `build` and negate it. `date_label` replaces the label for date columns (`label_for(family)`). `value_family` overrides the family used to parse the value: `in_last_days` takes a number even though the column is a date.

## Nulls

Every built test is wrapped in `fill_null(False)` before a negative operator negates it. So a null cell fails `equals 'x'` and passes `does not equal 'x'`, which is what Power Query does. `one_of` with `null` among its values also matches null cells.

## Values

`parse(raw, dtype, family, field)` turns the stored text into a value of the column's type:

| Family | Accepts |
|---|---|
| number | `int` for integer columns when the text is a whole number, otherwise `float` |
| date | ISO dates (`2025-03-01`; a longer text is cut to its date part for Date columns), ISO times for Time, ISO datetimes for Datetime |
| true/false | `true`/`false`, `yes`/`no`, `1`/`0`, in any case |
| text, other | the text unchanged |

Text that doesn't parse raises `bad_value`.

`condition(row, schema)` checks a single row and raises:

| Code | When |
|---|---|
| `missing_column` | the field is not in the input |
| `unknown_operator` | the operator key is not in `OPERATORS` |
| `operator_not_for_type` | the operator doesn't apply to the field's family (e.g. `contains` on a number) |
| `missing_value` | a one- or two-value operator has an empty value. Text columns accept `""`. |
| `bad_value` | a value doesn't parse as the field's type |
