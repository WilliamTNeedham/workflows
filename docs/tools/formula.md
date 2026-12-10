# Formula (`tools/formula.py`, key `formula`)

Creates or overwrites fields with expressions. Input → **Output**.

**Formulas** table, applied top to bottom:

| Column | Meaning |
|---|---|
| Output field | an existing field (overwritten) or a new name (added at the end) |
| Type | optional type to convert the result to, shown with friendly names (Decimal number, Whole number, Text, …; "Keep as is" is the default). See [datatypes](../engine/datatypes.md). |
| Expression | written in the [formula language](../formula/README.md), edited in the box under the table |

Each row can use fields created by the rows above it. The editor's field list includes them. At least one row is required, and every row needs an output field.
