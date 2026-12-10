# Glyph (`web/src/components/glyph.tsx`)

- `Svg({svg, className, style})`: draws SVG text inline (`aria-hidden`), 1em square, so it takes the surrounding text colour (icons use `currentColor`). Used for tool, type and tile icons that arrive as text from the registry.
- `Glyph({name})`: one of the page's own [icons](../icons.md).
