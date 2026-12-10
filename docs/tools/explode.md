# Expand List (`tools/explode.py`, key `explode`)

Gives each item of a list field its own row. The other fields are repeated on every row. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| List fields | (none) | Required. List fields only (`not_list_field`). Several fields are exploded side by side, so their lists must have the same length in each row. |
| Keep rows whose list is empty (as null) | on | An empty or null list gives one row with null. When off, those rows are dropped. |
| Position field name (optional) | (empty) | When set, adds a field holding each item's position in its list: 1, 2, 3… It is null on the row kept for an empty list. |

List fields come from [Parse JSON](json_parse.md) (a JSON array), or from Formula and Group By expressions that build lists. To split text on a delimiter into rows, use [Split Column](text_to_columns.md) in *Split to rows* mode.
