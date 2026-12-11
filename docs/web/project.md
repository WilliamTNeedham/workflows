# Project files (`web/package.json`, `tsconfig.json`, `index.html`)

- **`package.json`**: private ES-module package `workflow-web`. Scripts: `dev` (Vite), `typecheck` (`tsc --noEmit`), `build` (typecheck, then `vite build`), `preview`. Dependencies are exactly `react` and `react-dom`; dev dependencies exactly `vite` and `typescript`. Add nothing without asking.
- **`tsconfig.json`**: strict, `noUncheckedIndexedAccess`, `verbatimModuleSyntax`, `noEmit`, bundler resolution, automatic JSX. `paths` map `@uiwork/*` and `@assets/*` to the linked folders, and map `react` and `react-dom` types to UiWork's `node_modules/@types`, so this project needs no `@types` packages. (TypeScript 7 has no `baseUrl`; the paths are relative to this file.)
- **`index.html`**: the page: a `#root` element and the module script `src/main.tsx`.
