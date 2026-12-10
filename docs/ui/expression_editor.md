# Expression editor (`ui/expression_editor.py`)

`ExpressionEditor(columns, row_references=False)`: a monospace text box with two helpers underneath:

- **Insert field…**: inserts the field's reference at the cursor, written with `field_reference` from the [formula lexer](../formula/lexer.md), so a field called `a]b` is inserted as `[a]]b]`.
- **Insert function…**: inserts `Name(`. Tooltips show each function's category.

On every keystroke it compiles the text against `columns` and shows "Valid expression" or the rendered error (e.g. "Field 'x' is not in the input."). With no known columns it checks syntax only. With `row_references` on (Formula Across Rows) it also accepts [row references](../formula/rows.md) such as `[Row-1:amount]`, and still reports one whose field isn't in the input. It emits `edited(text)`. `set_text` replaces the text without emitting, and `set_columns` refreshes the field list.

The status colour comes from the label's object name (`valid` / `invalid` / `muted`) in the stylesheet.
