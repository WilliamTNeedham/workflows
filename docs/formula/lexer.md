# Lexer (`formula/lexer.py`)

`tokenize(source) -> list[Token]` turns the text into tokens. The list always ends with an `END` token positioned at the end of the text.

`Token(kind, text, position, value)`: `position` is the character offset used in error messages. `value` holds the parsed number, the text of a string literal, or a field name.

| Kind | Produced from |
|---|---|
| `NUMBER` | digits with an optional `.` and exponent (`1e-3`). `value` is an `int` when there is no dot or exponent. |
| `STRING` | `'…'` or `"…"`. A doubled quote of the same kind stands for one quote: `'it''s'` is `it's`, `"say ""hi"""` is `say "hi"`. The other kind of quote needs no doubling. |
| `FIELD` | `[…]`. `]]` inside stands for one `]`: `[a]]b]` is the field `a]b`. |
| `NAME` | a letter or `_`, then letters, digits or `_`. Keywords are names too; the parser recognises them. |
| `OPERATOR` | the longest match from `OPERATORS` (two-character operators are tried first) |
| `OPEN`, `CLOSE`, `COMMA` | `(` `)` `,` |

## Writing names and text safely

Two helpers build source text that reads back exactly, for code that generates expressions:

- `field_reference(name) -> str` gives `[` + the name with every `]` doubled + `]`. `field_reference("a]b")` is `[a]]b]`.
- `text_literal(value) -> str` gives the value in single quotes with every `'` doubled. `text_literal("it's")` is `'it''s'`; the empty text is `''`.

`read_quoted(source, start, close)` is the shared scanner: it reads from the opening character at `start` up to the first `close` that is not doubled, and returns the text with the doubling removed and the position after the closing character, or `None` when there is no closing character (the caller raises the unterminated error). The row references in [rows.md](rows.md) work on the unescaped name, so `[Row-1:a]]b]` reads the field `a]b`.

Whitespace is skipped. `//` starts a comment that runs to the end of the line. Errors: `formula_unterminated_string`, `formula_unterminated_field`, `formula_bad_number`, `formula_unexpected_character`.
