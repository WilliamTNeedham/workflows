# Formula text (`web/src/formula.ts`)

The two escapes every formula the UI generates goes through, the same as `field_reference` and `text_literal` in the engine's lexer.

- `fieldReference(name)`: `[name]`, a closing bracket doubled (`a]b` becomes `[a]]b]`).
- `textLiteral(value)`: `'value'`, a quote doubled (`it's` becomes `'it''s'`).

Nothing in the UI builds a field or a text literal any other way.
