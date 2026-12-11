# Small controls (`web/src/editors/controls.tsx`)

The compact, label-less controls UiWork does not have (see the gaps in [../README.md](../README.md#uiwork-gaps-built-in-workflow-for-now)), styled with theme tokens in [editors.css](settings-form.md#styles).

- `Icon`: an [editor icon](icons.md).
- `TextInput`: a text box with `value` and `onChange(text)`; `mono` for code-like text. It forwards a ref.
- `NumberInput`: a number box without steppers; `integer`, `minimum`; it keeps what is typed and reports a value only when the text is a valid number in range.
- `Check`: a styled checkbox, `checked`, `indeterminate`, with optional label children; used in tables and checklists.
- `IconButton`: a square icon button with a required accessible `label` (`flip` mirrors the icon).
- `Caption`: a small muted field caption.
- `Spinner`: a small busy mark with a text label for screen readers.
