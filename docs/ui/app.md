# App entry (`ui/app.py`)

`launch(path=None) -> int` reuses the running `QApplication` or creates one. It sets the application name, the Fusion style, the UI font (`ui_font()` from [theme.md](theme.md)) and the window icon (`assets/icons/app.svg`). It then opens a 1500×920 `MainWindow`, optionally with a workflow file, and runs the event loop, returning its exit code. The window applies the saved theme itself. The [command line](../cli.md) calls `launch` for `design`.
