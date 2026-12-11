# Themes and icons (`ui/theme.py`)

The designer has a **light** theme (Microsoft Fabric / Fluent 2) and a **dark** theme (VS Code Dark Modern). Both use neutral greys and one blue accent. Every colour, the stylesheet and every icon are asset files under `src/workflow/assets/`. This module loads them. Its only painting is `paint_tile`, the rounded icon tile shown on canvas cards, in the palette and in the Properties header.

## Assets

| File | Holds |
|---|---|
| `assets/themes/light.json`, `assets/themes/dark.json` | One theme each: its `label`, its `arrow` (the drop-down chevron file) and a named colour per token (below). |
| `assets/style.qss` | The Qt stylesheet for both themes, with `@token` placeholders instead of colours. |
| `assets/icons/*.svg` | 24×24 line icons drawn with `stroke="currentColor"`, so one file serves every theme and tone. |
| `assets/icons/arrow_dark.svg`, `arrow_light.svg`, `check_mark.svg`, `partial_mark.svg`, `radio_mark.svg` | Fixed-colour marks for the stylesheet (drop-down arrows, check boxes, radio buttons). The stylesheet loads them by path, which cannot be recoloured, so the light and dark arrows are separate files. |
| `assets/icons/app.svg` | The window icon. |

## Colour tokens

| Token | Used for |
|---|---|
| `bg`, `panel`, `border`, `border_strong` | Window background, panel surfaces, hairlines, stronger outlines (menus, popups, buttons) |
| `text`, `text_muted`, `text_faint` | Body text, secondary text, captions and placeholders |
| `accent`, `accent_hover`, `accent_pressed`, `accent_fg`, `accent_soft` | The blue accent, its states, text on it, and a pale tint for grid selection |
| `hover`, `active` | Hovered and selected list rows and buttons |
| `input`, `input_border` | Filled text boxes and drop-downs, and their outline |
| `scroll`, `scroll_hover` | Scroll bar handles |
| `header`, `grid_line`, `alt_row`, `null_text` | Data grid |
| `danger`, `warning`, `success` | Errors, warnings, valid formulas |
| `icon`, `icon_muted` | Icon tones |
| `canvas`, `canvas_dot`, `node`, `node_border`, `node_hover`, `node_shadow`, `node_text`, `node_detail`, `port`, `wire` | The workflow canvas. `node_hover` is the card outline under the mouse. `node_shadow` is `#AARRGGBB`; the card paints it in three layers of falling strength. |
| `cat_in_out`, `cat_rows`, `cat_columns`, `cat_clean`, `cat_combine`, `cat_group`, `cat_json` | One tone per tool category: blue, green, pink, amber, purple, teal and orange. A category's tone colours its icon and, at low alpha, the tile behind it. |

To add a theme, add `assets/themes/<name>.json` with every token and add the name to `THEME_NAMES`.

## API

- **`ASSETS`**: the assets folder. **`ICON_URL`**: its `icons` folder as a forward-slash path for the stylesheet.
- **`THEME_NAMES`** (`light`, `dark`) and **`DEFAULT_THEME`** (`light`).
- **`load_theme(name) -> Theme`**: reads the theme's JSON once and caches it. An unknown name gives the default theme.
- **`Theme`**:
  - `name`, `label`, `colors`.
  - `stylesheet`: `style.qss` with every `@token` replaced, computed once when the theme loads. `@icons` becomes `ICON_URL`, and any other token comes from `colors`, so the stylesheet can write `url(@icons/@arrow)`.
  - `color(key) -> QColor`.
  - `icon(name, tone="icon") -> QIcon`: the SVG with `currentColor` replaced by the tone's colour, rendered once at 96 px and cached on the theme. Tones are token names such as `icon`, `icon_muted`, `accent` or `accent_fg`.
  - `palette() -> QPalette`: the Qt palette roles mapped to tokens, including the disabled text colours. Widgets the stylesheet doesn't reach (Fusion-drawn parts) take their colours from it.
- **`ui_font(points=9.0, weight=Normal)`**: Segoe UI Variable Text, falling back to Segoe UI, Inter, Helvetica Neue and Arial.
- **`CATEGORY_TONES`**: category name to colour token (`Input & Output` is `cat_in_out`, `Clean Up` is `cat_clean`, and so on). **`category_tone(category)`** returns the token, or `accent` for an unknown category.
- **`paint_tile(painter, rect, theme, icon, category)`**: paints a rounded square (corner radius 28% of the width) filled with the category's tone at alpha 34, with the icon in the full tone at 60% of the width, centred. The canvas cards and palette rows call it.
- **`tile_pixmap(theme, icon, category, size, ratio)`**: the same tile as a transparent pixmap of `size` logical pixels at the given device pixel ratio, for the Properties header label.
- **`type_icon_name(dtype)`**: the column-type icon used in grid headers: `ABC` text (also enums), `123` integer, `1.2` decimal, `$` for `Decimal`, a tag for categoricals, a calendar for dates, a calendar with a clock for date-times, a clock for times, an hourglass for durations, a ticked box for booleans, `{}` for records (structs), a bulleted list for lists and arrays, and `…` for anything else.

## Switching

[main_window.md](main_window.md) applies a theme by setting the application palette and stylesheet, re-icons its actions, and passes the `Theme` to the canvas, palette, results and configuration panel, which repaint with it. The choice is saved in `QSettings` and restored at the next start.
