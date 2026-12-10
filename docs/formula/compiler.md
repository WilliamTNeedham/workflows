# Compiler (`formula/compiler.py`)

`compile_expression(source, columns=None, resolve=None) -> pl.Expr` parses the text and compiles the tree.

`Compiler(columns, resolve=None)` walks the tree:

| Node | Polars |
|---|---|
| `Literal` | `pl.lit(value)` |
| `FieldRef` | `resolve(name)` first (see below), otherwise `pl.col(name)`. When `columns` is given, an unknown name raises `formula_unknown_field`. Pass `None` to skip the check (the editor does this when no input schema is known). |
| `Unary` | `-expr` or `~expr` |
| `Binary` | the matching Python operator from `BINARY_OPERATORS` (`&`, `\|`, `==`, `+`, `/` …) applied to the two expressions |
| `Conditional` | `pl.when(c1).then(v1).when(c2).then(v2)….otherwise(else or null)` |
| `Call` | looked up in `FUNCTIONS`. The argument count is checked, then each argument is wrapped in an `Argument` (compiled expression plus, for literals, the raw value) and passed to the function's builder. |

The output is an ordinary Polars expression, so it is optimised and run inside the query engine together with the rest of the workflow.

## Resolving names

`resolve` (`Resolve = Callable[[str], pl.Expr | None]`) lets a tool give some field names its own meaning. For each `[name]` the compiler calls it first. An expression is used as is, and `None` falls back to an ordinary field. [Formula Across Rows](../tools/multi_row_formula.md) passes [row_resolver](rows.md) so `[Row-1:amount]` reads the row above.
