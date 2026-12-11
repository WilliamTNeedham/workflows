# Vite configuration (`web/vite.config.ts`)

- **Plugin**: UiWork's `themeCheck` runs on `themes.json` in every dev start and build. It fails the build when the theme leaves out a required token or component state or has too little contrast, so theme mistakes cannot ship.
- **Aliases**: `@uiwork` is `../../UiWork/src`; `@assets` is `src/workflow/assets` (the shared icons). `resolve.dedupe` keeps one copy of React between this project and UiWork.
- **JSX**: `oxc.jsx.workflow: "automatic"` (Vite 8 compiles with oxc, not esbuild), so no React import is needed in components.
- **Server**: port 5173 with `strictPort`; the dev server may read the repository and UiWork.
- **Build**: writes to `src/workflow/webui/static`, which the host serves ([../webui/scheme.md](../webui/scheme.md)); the folder is emptied first and ignored by git.
