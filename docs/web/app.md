# The app (`web/src/app.tsx`)

Creates the [`Controller`](controller.md) with a fresh [`Store`](store.md) once, calls `controller.start()` in an effect and provides the controller to everything below.

- `Themed`: UiWork's `Theme` with [`themes.json`](themes.md), switched by `state.theme`.
- `Toaster` + [`Notifier`](components/notifier.md): the toast stack.
- `Content` follows `state.phase`: *connecting* shows "Connecting…", *failed* shows `Failed` (the problem's text: no host, protocol mismatch), *ready* shows `Shell`.
- `Shell`: UiWork's `AppShell` with the [`Header`](components/header.md) as its header, the [`Palette`](components/palette.md) (and a splitter that resizes it) as the sidebar, and the [`Workspace`](components/workspace.md) as the main area. The sidebar width is the CSS variable `--side-width`, set from `state.layout.side` (0 and no sidebar content when the Tools panel is hidden). `Shell` also installs the [keyboard shortcuts](use-shortcuts.md).
