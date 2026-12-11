# Themes (`web/src/themes.json`)

The light and dark theme in UiWork's JSON format: `tokens` (colours, sizes, shadows and the like), `keyframes` and `components` (per component, part and state styling). UiWork's `Theme` writes each token as a CSS variable, `--<token>`, which [styles.css](styles.md) and the other stylesheets use.

**Base.** The file is UiWork's own look: its demo theme (`UiWork/demo/themes.json`, described in UiWork's `docs/demo/themes.md`), copied whole, with the orange accent, the `background` page under the header and the Tools list, and the work areas raised on `panel` with `radius-large` corners and `shadow-canvas`. `dark` extends `light` and replaces the colours and shadows, as in UiWork.

**Workflow's changes to the base.**

- Denser sizes for a desktop tool: `text-size` 0.8125rem (added), `text-small`, `text-smaller` 0.75rem, `text-control` 0.8125rem, `control-size` 2rem, `option-size` 1.75rem, `row-size` 1.5rem, `nav-size` 1.75rem, `icon-size` 1rem, `mark-size` 0.75rem.
- `page` also sets `font-family: {font}` (Segoe UI Variable first), `font-size: {text-size}` and `line-height: 1.4`.
- The `menu` trigger is flat, like a desktop menu bar: transparent, no border or shadow, normal weight, `surface-hover` under the pointer.

**Workflow's own tokens**, mostly written as references to UiWork's so they follow the theme:

| Token | Value |
|---|---|
| `font`, `mono` | Segoe UI Variable / Cascadia Mono stacks |
| `faint`, `null-text` | `{disabled}` |
| `line-strong` | `{border-soft}` |
| `surface-strong` | `{surface-hover}` |
| `accent-active`, `accent-pressed` | `{accent-soft}`, `{accent-hover}` |
| `warning` | amber, light and dark values |
| `canvas`, `wire` | the workflow canvas and the wires, light and dark values |
| `node`, `node-border`, `node-border-hover`, `node-text`, `node-detail`, `node-shadow`, `port` | `{panel}`, `{border-soft}`, `{border}`, `{foreground}`, `{muted}`, `{shadow-card}`, `{border}` |
| `alt-row`, `grid-line` | the data grid's striping and lines, light and dark values |
| `scrollbar-thumb`, `scrollbar-thumb-hover` | `{border}`, `{muted}` |
| `cat-in-out`, `cat-rows`, `cat-columns`, `cat-clean`, `cat-combine`, `cat-group`, `cat-json` | one colour per tool category, light and dark values |

The file is checked on every dev start and build ([vite.config.md](vite.config.md)). To change a colour, change the token, never a hex value in CSS. To take a newer UiWork look, copy its demo theme again and re-apply the changes listed above.
