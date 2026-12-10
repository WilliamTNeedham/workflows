# expr.py

PySpark Column expressions built on [code.md](code.md) documents. An `Expr` knows its precedence, so parentheses are written only where Python needs them.

## Expr

`Expr(doc, level=ATOM, value=MISSING, inverse=None)`

| Member | Is |
|---|---|
| `doc` | The expression's document. |
| `level` | Its precedence: `OR` < `COMPARE` < `AND` < `ADD` < `MULTIPLY` < `UNARY` < `ATOM`. These are Python's levels for the Column operators (`|`, `&`, `==`, `+`, `*`, `-x`/`~x`), so `(a > 1) & (b < 2)` gets its parentheses and `a * b + c` does not. |
| `value` | The Python value when the expression is a literal (`raw(3)`), else `MISSING`. `literal` tells which. Translations use it to specialise: `F.pmod("a", 3)` for a positive literal divisor, `F.lit(1 - n)` computed at export. |
| `inverse` | The expression's opposite where there is a direct one: `isNull()` carries `isNotNull()` and the other way round, so `invert` writes `F.col("x").isNotNull()` instead of `~F.col("x").isNull()`. |
| `column()` | The expression as a Column: a literal becomes `F.lit(value)`. |
| `wrapped(level, strict)` | The document, in parentheses if its level is lower than `level` (or equal, when `strict`). |
| `method(name, *arguments)` | `expr.name(…)`. |
| `cast(kind)`, `alias(name)` | `.cast("kind")`, `.alias("name")`. |
| `index(position)` | `expr[position]`, for a struct field or an array element. |

## Builders

| Function | Returns |
|---|---|
| `raw(value)` | A literal. It is written as plain Python (`3`, `"x"`), which PySpark accepts in comparisons and arithmetic. `column()` turns it into `F.lit(...)` where a Column is required. |
| `lit(value)` | `F.lit(value)`. |
| `ref(name)` | A column name as PySpark resolves it: plain names as a string, and names with a dot or a backtick in backticks with inner backticks doubled (``"`address.city`"``), so they are taken literally. |
| `col(name)` | `F.col(ref(name))`. |
| `code(text, level=ATOM)` | An `Expr` from ready-made code. |
| `f(name, *arguments)` | `F.name(…)`. A plain `F.col("x")` argument is written as just `"x"` where PySpark accepts a column name: the first argument unless the function is in `NOT_BY_NAME` (`when`, `lit`, `format_string`, `locate`, `concat_ws`, `call_function`, `make_interval`, `log`, `array_repeat`), and every argument for the functions in `BY_NAME` (`coalesce`, `concat`, `struct`, `array`, `greatest`, `least`, `arrays_zip`, `min_by`, `max_by`, `nanvl`, `nullif`). |
| `binary(symbol, left, right)` | `left symbol right` as an `Infix`, joined to `left`'s infix when it is at the same level, with parentheses added by precedence. Two literals get `F.lit` on the left so the result is a Column. |
| `every(parts)`, `either(parts)` | The parts joined with `&` / `|`. |
| `negate(value)` | `-value`. A numeric literal is negated at export. |
| `invert(value)` | `~value`, or `not value` for a boolean literal, or `value.inverse` when there is one. |
| `when(branches, otherwise)` | `F.when(c1, v1).when(c2, v2).otherwise(v)` as a loose `Chain`. A null `otherwise` is left out, since `F.when` already gives null. |
