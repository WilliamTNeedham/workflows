# Tool tile (`web/src/components/tool-tile.tsx`)

The rounded square with a tool's icon. The SVG comes from the registry and is tinted by the tool's category colour: `CATEGORY_TONES` maps each category to a theme token (`--cat-in-out` and so on), `toneOf` gives the CSS value, and `size` sets the tile size. Used by the node card, the palette and Properties.
