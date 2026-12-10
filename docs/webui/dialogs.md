# Native dialogs (`webui/dialogs.py`)

The web page never opens a file dialog itself; it asks Python, so the user gets the operating system's.

- **`Dialogs`**: the interface the bridge uses: `open_file(title, filter, start)` and `save_file(title, filter, start)` return a path or `None` when cancelled; `ask_save(name)` returns a `Choice`.
- **`Choice`**: `save`, `discard`, `cancel`.
- **`NativeDialogs(parent)`**: `QFileDialog` and a Save / Discard / Cancel `QMessageBox`.

Tests give the bridge a scripted `Dialogs` that returns prepared answers, so no dialog ever opens in a test.
