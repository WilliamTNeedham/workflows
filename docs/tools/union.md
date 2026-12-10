# Append Rows (`tools/union.py`, key `union`)

Stacks rows from any number of inputs. Input **Inputs** accepts many wires. Their order is the order the wires were connected. Output: **Output**.

| Setting | Default | Notes |
|---|---|---|
| Line up fields | By name | See below. |
| Fields with different types | Widen to a common type | **Widen to a common type**: e.g. Int64 + Float64 gives Float64. **Convert to text**: a field whose type differs between inputs becomes text in all of them (record and list fields give `nested_field`). **Stop with an error**: gives `append_type_mismatch` naming the field and both types. |
| Source field (optional) | (empty) | A new text field saying which input each row came from. A name an input already has gives `duplicate_field`. |
| Source labels, one per line | (empty) | The value of the source field for each input in order; a missing or blank line gives `Input 1`, `Input 2`, ... |

| Line up fields | Behaviour |
|---|---|
| By name | Fields with the same name are stacked. A field missing from some inputs is null for their rows. |
| By position | Each later input's fields are renamed to the first input's names by position, then stacked by name. Extra trailing fields keep their own names. |
| Only fields in every input | Fields missing from any input are dropped; the rest are stacked by name in the first input's order. |
