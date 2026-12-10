# Formula Across Rows (`tools/multi_row_formula.py`, key `multi_row_formula`)

Computes a field from values in other rows. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Output field | (none) | Required. A new field, or an existing one to overwrite. |
| Type | (keep) | Optional cast of the result, using the [Select types](../engine/datatypes.md), shown with friendly names. |
| Expression | (empty) | A [formula](../formula/README.md) that can also use row references. |
| Restart for each (optional) | (none) | Row references never reach across groups. Rows keep their order. |
| Rows that don't exist count as | Null | The value used for a reference before the first row or after the last row (of the group). **0 or empty text** gives 0 for number fields and `""` for text. |

## Row references

`[Row-1:amount]` is `amount` in the row above, and `[Row+1:amount]` in the row below. Any offset works: `[Row-12:amount]` is twelve rows up. Plain `[amount]` is the current row. See [formula/rows.md](../formula/rows.md).

```
[amount] - [Row-1:amount]                       change from the row before
([Row-1:amount] + [amount] + [Row+1:amount]) / 3   three-row moving average
```

The expression editor checks row references too, including that the field exists. Sort the data first if "previous" should follow another order.
