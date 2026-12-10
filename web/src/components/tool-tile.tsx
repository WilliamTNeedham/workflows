/// docs/web/components/tool-tile.md
import type { CSSProperties } from "react";
import type { Tool } from "../protocol";
import { Svg } from "./glyph";

export const CATEGORY_TONES: Readonly<Record<string, string>> = {
  "Input & Output": "cat-in-out",
  "Rows": "cat-rows",
  "Columns": "cat-columns",
  "Clean Up": "cat-clean",
  "Combine": "cat-combine",
  "Group & Pivot": "cat-group",
  "JSON": "cat-json",
};

export function toneOf(category: string): string {
  return "var(--" + (CATEGORY_TONES[category] ?? "accent") + ")";
}

export function ToolTile({ tool, size }: { tool: Tool; size: number }) {
  const style = { "--tone": toneOf(tool.category), "--tile": size + "px" } as CSSProperties;
  return <Svg svg={tool.svg} className="tile" style={style} />;
}
