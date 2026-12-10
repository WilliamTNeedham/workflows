# Running Total (`tools/running_total.py`, key `running_total`)

Adds a running calculation for each chosen field, in row order. Input → **Output**.

| Setting | Default | Notes |
|---|---|---|
| Fields to total | (none) | Required. |
| Calculation | Sum | **Sum**, **Average**, **Product**: number fields only (`not_number_field`). **Min**, **Max**: numbers or dates. **Count**: any type; counts the non-null values so far. |
| Restart for each | (none) | Optional group fields. The calculation restarts for each combination of their values, but rows keep their original order. |
| Order rows by | (none) | Optional. The calculation runs in this field's order instead of the input order; rows stay where they are. |
| Direction | Top to bottom | **Bottom to top** runs from the last row up. |
| Rows with a missing value | Leave empty | The row shows null and the total carries on in the next row. **Repeat the previous value** shows the total so far instead. |
| New field name prefix / New field name suffix | `RunTot_` / (empty) | The result for `amount` goes to `RunTot_amount`. An existing field with that name is replaced. |
