# Preferences (`webui/preferences.py`)

`Preferences(settings)` wraps a `QSettings` (the app uses `QSettings("Workflow", "WebDesigner")`, separate from the Qt designer's).

| Key | Meaning |
|---|---|
| `theme` | `light` or `dark`; anything else reads as `light`. |
| `layout` | Panel sizes as JSON text. The frontend owns its shape; Python only stores and returns it, and returns `None` when it is missing or unreadable. |
| `folder` | The folder of the last opened or saved workflow, the start of the next dialog. |
| `geometry` | The window's, kept by `window.py` in the same settings. |

`read()` gives the `load_preferences` reply. `write(theme, layout, replace_layout)` stores a valid theme, and the layout only when the request carried the key (`replace_layout`), then syncs to disk.
