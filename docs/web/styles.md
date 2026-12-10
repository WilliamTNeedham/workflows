# Styles (`web/src/styles.css`)

The page's layout and the in-house components' look: toolbar, palette, cards, splitters, canvas and node cards, ports, Properties, data grid and Messages. Only theme variables are used for colour, so light and dark need no extra rules ([themes.md](themes.md)). Sizes that the code also needs (card size, grid row height) are constants in [geometry.ts](geometry.md) and `data-grid.tsx`; inline styles carry them to the DOM, and CSS carries everything else. UiWork components bring their own styling through the theme.

Two more stylesheets belong to the designer's chrome and are imported by their components: `canvas.css` (canvas, wires, cards, ports, selection box, context menu) and `chrome.css` (toolbar, palette, splitters, menu icons). Rules that restyle a UiWork part (the flat toolbar buttons) use a class plus the toolbar ancestor so they outrank the theme's rules.
