# Select and combo box (`web/src/editors/select.tsx`)

- `Select({value, options, onChange, label, placeholder, searchable, disabled})`: a button that opens a listbox popover (`SelectList`). `Option` is `{value, label, detail?, group?}`. Keys move, Enter picks, typing finds a label; with `searchable` there is a search box above the list. The button shows the label of the stored value and keeps the key unchanged, so choices show labels and store keys.
- `ComboBox({value, suggestions, onChange, label, placeholder, mono})`: a text box with a list of suggestions (distinct values, column names). Typing is the value; picking a suggestion replaces it. The list filters as you type and does not take focus from the box.
- `SelectList`: the popover list shared by both.
