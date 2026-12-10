# Join keys (`tools/join_keys.py`)

Key matching shared by [Join](join.md) and [Lookup](lookup.md).

- `read_pairs(rows, first, second, label)`: the non-empty pairs of a key table, such as Left field ↔ Right field. None raises `missing_setting` with `label`.
- `key_columns(left, right, pairs, ignore_case, trim)`: one hidden key column per pair on each side (`__left_key_0`, `__right_key_0`, …) and the expressions that make them. Both sides of a pair are cast to one type with `target_type`: text with text stays text, equal types stay, integers meet as Int64, other numbers as Float64, dates and datetimes as Datetime (µs), anything else as text. For text keys, `trim` strips surrounding spaces and `ignore_case` lowercases. Missing fields raise `missing_column`.
- `chosen(value, available)`: the ticked fields in input order, or all of them when none are ticked; an unknown name raises `missing_column`.
- `clash_renames(taken, names, prefix, suffix)`: new names for the fields in `names` that clash with `taken`, as prefix + name + suffix, repeated until unique. With both empty the prefix is `Right_`.
