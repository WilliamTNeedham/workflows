# Formula language (`src/workflow/formula`)

Filter conditions and Formula expressions use a small language that compiles **directly to a Polars expression**, with no row-by-row Python. Pipeline: [lexer](lexer.md) → [parser](parser.md) → [compiler](compiler.md), using the [function library](functions.md). The entry point is `compiler.compile_expression(source, columns, resolve)`. [rows.md](rows.md) adds row references for Formula Across Rows.

## Syntax

| Element | Examples |
|---|---|
| Field | `[Amount]`, `[Order Date]`: any characters inside the brackets, with `]]` for a literal `]` (`[a]]b]` is the field `a]b`) |
| Row reference | `[Row-1:Amount]`, `[Row+1:Amount]`: Formula Across Rows only, see [rows.md](rows.md) |
| Text | `'North'` or `"it's"` (either quote). Double the quote you opened with to include it: `'it''s'`, `"say ""hi"""`. |
| Number | `42`, `3.14`, `.5`, `1e6` |
| Constants | `true`, `false`, `null` |
| Arithmetic | `+ - * / %`, unary `-`. `+` joins two text values. |
| Comparison | `=` or `==`, `!=` or `<>`, `< <= > >=` |
| Logic | `AND` / `&&`, `OR` / `\|\|`, `NOT` / `!` |
| Conditional | `IF c THEN a ELSEIF c2 THEN b ELSE d ENDIF` (`ELSEIF` and `ELSE` optional; no `ELSE` gives null) |
| Call | `Name(arg, …)`; function names ignore case |
| Comment | `// to the end of the line` |

Code that builds expressions should use `lexer.field_reference(name)` and `lexer.text_literal(value)` (see [lexer.md](lexer.md)) instead of adding brackets and quotes by hand.

Keywords ignore case. Precedence, lowest first: `OR`, `AND`, `NOT`, comparisons, `+ -`, `* / %`, unary minus. So `NOT [a] = 1 AND [b]` means `(NOT ([a] = 1)) AND [b]`.

## Nulls

Nulls follow SQL rules: `null + 1` is null, `null = 1` is null, `null AND false` is false, `null OR true` is true. Filter sends rows whose condition is null to the **False** output.

## Errors

All are `EngineError`s with a position where it helps. The expression editor shows them live as you type.

| Code | Meaning |
|---|---|
| `formula_empty` | nothing to compile |
| `formula_unexpected_character` | a character the language doesn't use |
| `formula_unterminated_string` / `_field` | missing closing quote or `]` |
| `formula_bad_number` | e.g. `1.2.3` |
| `formula_unexpected` / `_end` | a token in the wrong place, or the text ends too early |
| `formula_unknown_name` | a bare word that is not a keyword or a function call (usually a field missing its brackets) |
| `formula_unknown_field` | `[Field]` not in the input |
| `formula_unknown_function`, `formula_argument_count` | bad call |
| `formula_literal_required` | an argument that must be a fixed value (e.g. Round's digits) was given a field |
| `formula_whole_number_required` | an argument that must be a whole number (e.g. PadLeft's length) was given other text |
| `formula_unknown_unit` | bad date unit |

`__init__.py` holds only the doc pointer.
