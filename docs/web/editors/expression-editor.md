# Expression editor (`web/src/editors/expression-editor.tsx`)

The editor for EXPRESSION settings: a textarea over a highlighted mirror (`highlight` colours fields, text, numbers, function names and operators with the same lexing rules as the engine), a toolbar and a status line.

- **Insert field** opens a searchable list of the available columns and inserts `[name]` through [`fieldReference`](../formula.md); the list is the setting's columns plus its `extra_fields`, and `row_references` is passed to the check.
- **Insert function** opens the registry's functions grouped by category, with their signatures; inserting writes the name and the open bracket at the caret.
- **Validation**: the text is checked by the host's expression check 250 ms after the last key; the result appears below as an error (with its message and position) or "Valid expression", and the check is skipped while the text is blank.
- Inserting restores focus to the textarea after the popover closes.
