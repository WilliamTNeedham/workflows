# Parser (`formula/parser.py`)

`parse(source) -> Expression` builds a syntax tree with a Pratt (precedence-climbing) parser.

## Tree nodes (frozen dataclasses)

| Node | Fields |
|---|---|
| `Literal` | `value` (number, text, bool or `None`) |
| `FieldRef` | `name`, `position` |
| `Unary` | `operator` (`"neg"` or `"not"`), `operand` |
| `Binary` | `operator` (a name such as `"add"` or `"eq"`), `left`, `right` |
| `Call` | `name` (as written), `arguments`, `position` |
| `Conditional` | `branches` (a tuple of `(condition, value)`), `otherwise` (or `None`) |

## Precedence

`BINARY` maps each operator spelling to `(binding power, name)`: `OR` 1, `AND` 2, comparisons 4, `+ -` 5, `* / %` 6. Prefix `NOT`/`!` parses its operand at power 3, so it binds looser than comparisons. Unary `-`/`+` parse at power 7. All binary operators are left-associative.

## Notes

- Keywords (`KEYWORDS`) ignore case. A name followed by `(` is a function call. Any other non-keyword name raises `formula_unknown_name`.
- `IF … THEN … [ELSEIF … THEN …]* [ELSE …] ENDIF` becomes one `Conditional`.
- Leftover tokens after a complete expression raise `formula_unexpected`. Running out of tokens raises `formula_unexpected_end`. Empty input raises `formula_empty`.
