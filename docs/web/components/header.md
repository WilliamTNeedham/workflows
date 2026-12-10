# Header (`web/src/components/header.tsx`)

The toolbar in UiWork's app shell header, built from the [commands](../commands.md) table:

- Four UiWork `Menu`s, drawn flat like a desktop menu bar by the theme: **File** (New, Open…, Save, Save as…, Export to Fabric…, Exit), **Edit** (Undo, Redo, Cut, Copy, Paste, Duplicate, Delete, Rename…, Select all, Zoom to fit), **View** (Light theme, Dark theme, the three panels as checkable items, Reset layout) and **Workflow** (Run, Run to here, Clear cached results). Items carry the command's icon and are disabled when the command is.
- Toolbar buttons: Undo, Redo | **Run** (accent) and Run to here | the document name with a `●` while dirty | **Export to Fabric** at the far right, which saves the workflow as a Fabric PySpark notebook ([../../spark/README.md](../../spark/README.md)). The theme is chosen in the View menu. Each has a tooltip with its shortcut, such as "Run the whole workflow (F5)". Undo and Redo follow the history, Run is disabled while a run is in progress and Run to here needs exactly one selected tool. Below 1180 px the labels of the plain buttons are hidden and only icons remain.

The component reads one string of enabled flags from the store, so it does not re-render while the canvas pans or zooms. Menu items cannot show shortcut hints (a UiWork gap); the context menu and the tooltips do.
