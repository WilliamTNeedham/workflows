# Interface icons (`web/src/icons.ts`)

The icons of the page's own chrome (run, run to, export, new, open, save, search, chevrons, more, fit, dismiss, undo, redo, cut, copy, paste, duplicate, remove (the delete icon), rename, select all), imported as text from `src/workflow/assets/icons/*.svg` through the `@assets` alias (`?raw`), so the SVG files stay the only drawing. `ICONS` maps names to SVG text and `IconName` is the key type. Tool and type icons are not here: they come from the registry.
