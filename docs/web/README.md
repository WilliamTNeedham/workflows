# The web frontend (`web/`)

The React 19 + TypeScript designer that runs inside the Python host's web view ([../webui/](../webui/README.md)). It talks to Python only through the [bridge](../webui/bridge.md) and owns the open document.

## Dependencies (kept to the minimum)

| Kind | Packages |
|---|---|
| Workflow | `react`, `react-dom` |
| Development | `vite`, `typescript` |
| Linked, not installed | **UiWork** (`C:\Users\Willi\Documents\UiWork`), through the `@uiwork` alias: its theme, app shell, buttons, menu, tabs, accordion, text field, tooltip and toast, used only through its documented API. The React type definitions are taken from UiWork's `node_modules` by `tsconfig.json` `paths`. |

There is no React Flow, no state library, no grid library. The canvas, the data grid and the store are small in-house code.

## Running

```
cd web
npm install
npm run dev          # Vite on http://localhost:5173
npm run typecheck    # tsc --noEmit
npm run build        # typecheck, then vite build into src/workflow/webui/static
```

The page must be opened by Workflow (it needs the `QWebChannel`); a plain browser shows a message saying so. `workflow` opens the committed build; after changing `web/src`, run `npm run build` and commit `src/workflow/webui/static`. `workflow web --dev` installs dependencies, starts the dev server and opens the window ([../webui/app.md](../webui/app.md)). To run the server yourself: `npm run dev` and, in another terminal, `WORKFLOW_WEB_DEV=http://localhost:5173 workflow web`.

## Architecture

```
 Bridge (bridge.ts)  ◄──►  Controller (controller.ts)  ──►  Store (store.ts)  ──►  React components
   typed promises            every action; the only             one immutable          read with
   over QWebChannel          writer of the store                 AppState               useAppState(selector)
```

- **One owner per piece of state.** The `Store` holds a single immutable `AppState`; only the `Controller` changes it (with `store.set`). Components read slices with `useAppState(selector)` (`useSyncExternalStore`) and call controller methods. No component keeps state that matters to another, except small local view state (the search box text, a drag in progress).
- **The document is immutable.** `doc.workflow` is replaced, never edited, so *dirty* is `doc.workflow !== doc.saved`, and undo/redo (to come) is a stack of workflows.
- **Everything slow is asynchronous.** Previews are debounced (250 ms for edits, immediate for selection) and guarded by a sequence number, so an older answer never overwrites a newer one. A run replaces `run.result`; cards show its row counts.
- **Errors are data.** Every reply is `{ok: true, …}` or `{ok: false, problems}`; the controller turns problems into toasts, the Messages tab or the data panel's notice.
- **Looks are tokens.** Colours, spacing and shapes come from [themes.json](themes.md) (light and dark) through UiWork's `Theme`; [styles.css](styles.md) only uses `var(--token)`.

## Files

| File | Docs |
|---|---|
| `src/main.tsx`, `src/app.tsx` | [main.md](main.md), [app.md](app.md) |
| `src/protocol.ts`: the bridge's JSON types | [protocol.md](protocol.md) |
| `src/bridge.ts`: the typed client | [bridge.md](bridge.md) |
| `src/store.ts`, `src/store-react.tsx` | [store.md](store.md), [store-react.md](store-react.md) |
| `src/controller.ts` | [controller.md](controller.md) |
| `src/formula.ts`, `src/node-config.ts`, `src/transforms.ts`, `src/column-actions.ts`: formula escapes, settings helpers, column transforms, the column-menu actions as workflow edits | [Formula](formula.md), [node-config.md](node-config.md), [transforms.md](transforms.md), [column-actions.md](column-actions.md) |
| `src/editors/*`: popovers, menus, selects and the settings editors | [editors/](editors/settings-form.md): [popover](editors/popover.md), [controls](editors/controls.md), [menu](editors/menu.md), [select](editors/select.md), [value-list](editors/value-list.md), [value-row](editors/value-row.md), [context](editors/context.md), [icons](editors/icons.md), [expression-editor](editors/expression-editor.md), [conditions-editor](editors/conditions-editor.md), [table-editor](editors/table-editor.md), [setting-editor](editors/setting-editor.md), [settings-form](editors/settings-form.md) |
| `src/data/*`: the data panel's menus, dialogs and row paging | [data/column-menu.md](data/column-menu.md), [data/dialogs.md](data/dialogs.md), [data/use-rows.md](data/use-rows.md) |
| `src/workflow.ts`, `src/geometry.ts`, `src/format.ts`, `src/icons.ts` | [workflow.md](workflow.md), [geometry.md](geometry.md), [format.md](format.md), [icons.md](icons.md) |
| `src/history.ts`, `src/commands.ts`, `src/use-shortcuts.ts`, `src/menu-rows.ts`: undo history, the command table, keyboard shortcuts, context-menu rows | [history.md](history.md), [commands.md](commands.md), [use-shortcuts.md](use-shortcuts.md), [menu-rows.md](menu-rows.md) |
| `src/themes.json`, `src/styles.css` | [themes.md](themes.md), [styles.md](styles.md) |
| `src/components/*.tsx` | [components/](components/README.md) |
| `vite.config.ts`, `env.d.ts` | [vite.config.md](vite.config.md), [env.md](env.md) |
| `package.json`, `tsconfig.json`, `index.html` | [project.md](project.md) |

## What works now (the first slice)

Start-up handshake and registry; opening a workflow (File ▸ Open, or the path on the command line); cards and wires with pan, smooth zoom at the cursor, card drag and fit to view; adding tools by dragging from the palette or double-clicking; selection driving an editable Properties panel (a Name box and an editor for every setting kind) and a virtualised data grid with typed headers, column menus that become workflow steps, an output-port picker and paging through a run's result; Run and Run to here with row counts and "reused" on the cards, Messages tab, toasts; New, Save, Save as with the native dialogs and the dirty/close protocol; light and dark themes and panel sizes remembered.

## Canvas and document editing

Wires (drag from a port in either direction with a live preview, snap to ports, replace on exclusive inputs, loops refused with a notice, select and delete, reconnect by dragging an end), selection (click, Ctrl or Shift toggles, box select, select all), card moves on an 8 px grid, pan and wheel and Ctrl+wheel zoom, right-click and `⋯` menus, copy, cut, paste and duplicate through the host's clipboard slots, undo and redo with 400 ms coalescing, keyboard shortcuts, File / Edit / View / Workflow menus and toolbar, a collapsible searchable palette, panel show, hide, reset and remembered sizes. See [components/canvas.md](components/canvas.md), [history.md](history.md), [commands.md](commands.md).

## UiWork gaps (built in Workflow for now)

- A pannable, zoomable **canvas** with cards, ports and wires (`components/canvas.tsx`, `node-card.tsx`, `geometry.ts`).
- A **virtualised data grid** with a sticky header, row gutter, typed headers with menus, resizable columns and paged rows; UiWork's table has neither virtualisation nor custom headers (`components/data-grid.tsx`).
- A **splitter** (resize handle with keyboard support) (`components/splitter.tsx`).
- A positioned **context menu** (`components/context-menu.tsx`): UiWork's `Menu` only opens from its own button. UiWork's `Menu` items also cannot show a shortcut hint, and `Accordion` titles cannot carry a count badge or `TextField` hide its label, so the palette's category headers and search box are in-house (`components/palette.tsx`).
- A coloured **tool tile** for tool and category icons (`components/tool-tile.tsx`).
- **Compact form controls** (`editors/controls.tsx`, `select.tsx`): a label-less text box, a stepper-less number input, a styled checkbox for tables and checklists, a select and a combo box (editable, with suggestions). UiWork's `TextField`, `Dropdown` and `NumberField` always carry a label and a bigger box.
- An **anchored popover** with flip and clamp, and a **cascading menu** with submenus and a keyboard model (`editors/popover.tsx`, `menu.tsx`); UiWork's `Menu` opens only from its own button and has no submenus.
- A **text area with syntax highlighting**, a **value checklist** with search and Select all, and a **container-query table or card editor** (`editors/expression-editor.tsx`, `value-list.tsx`, `table-editor.tsx`).
- Workflow's own **dialog theme** (`themes.json`): UiWork's `Dialog` is used, but the demo theme's styling is not part of the library.
- Theme tokens specific to Workflow (`canvas`, `node`, `port`, `wire`, `cat-*`, grid colours) live in `themes.json` next to UiWork's.
