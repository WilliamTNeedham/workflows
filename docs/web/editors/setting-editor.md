# Setting editor (`web/src/editors/setting-editor.tsx`)

Chooses the editor for one setting by its `kind`, with its label above (checkboxes carry their own):

TEXT and MULTILINE (text box, textarea; a `secret` text is a password box, and a `suggest` text is a [ComboBox](select.md) offering `suggestions(key)` while accepting any text), INTEGER and NUMBER ([NumberInput](controls.md), with `minimum`), BOOLEAN ([Check](controls.md)), CHOICE ([Select Columns](select.md): labels shown, keys stored), FILE_OPEN and FILE_SAVE (a text box and a Browse button that asks the host through `pick`, the host answers with the chosen path, relative to the workflow when it can be; a save kind reads "Save to…"), COLUMN ([Select Columns](select.md) of the input's columns), COLUMNS (a searchable [checklist](value-list.md) with Select all), EXPRESSION ([expression editor](expression-editor.md)), TABLE ([table editor](table-editor.md)) and CONDITIONS ([conditions editor](conditions-editor.md)).

Every change goes through the context's `set`.
