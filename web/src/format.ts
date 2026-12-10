/// docs/web/format.md
import type { Cell, Column } from "./protocol";

export const PAGE_ROWS = 500;
export const NULL_TEXT = "null";
export const JSON_LIMIT = 200;
export const TIP_LIMIT = 1200;
const DISPLAY_DIGITS = 9;
const ELLIPSIS = "…";

export function shortened(text: string, limit: number): string {
  return text.length <= limit ? text : text.slice(0, limit) + ELLIPSIS;
}

export function compactJson(value: Cell): string {
  return JSON.stringify(value);
}

export function prettyJson(value: Cell): string {
  return JSON.stringify(value, null, 2);
}

function parsed(text: string): Cell {
  try {
    return JSON.parse(text) as Cell;
  } catch {
    return text;
  }
}

export function cellText(value: Cell, column: Column): string {
  if (value === null) {
    return NULL_TEXT;
  }
  if (column.nested === "json") {
    return shortened(String(value).replace(/\s*\n\s*/g, " "), JSON_LIMIT);
  }
  if (column.nested !== null) {
    return shortened(compactJson(value), JSON_LIMIT);
  }
  if (typeof value === "number") {
    const rounded = Number(value.toFixed(DISPLAY_DIGITS));
    return column.kind === "decimal" && Number.isInteger(rounded) ? rounded.toFixed(1) : String(rounded);
  }
  return String(value);
}

export function cellTip(value: Cell, column: Column): string | undefined {
  if (value === null || column.nested === null) {
    return undefined;
  }
  return shortened(prettyJson(column.nested === "json" ? parsed(String(value)) : value), TIP_LIMIT);
}

export function count(value: number): string {
  return value.toLocaleString("en-US");
}

export interface Fonts {
  body: string;
  head: string;
}

let canvas: CanvasRenderingContext2D | null = null;

export function readFonts(): Fonts {
  const style = getComputedStyle(document.body);
  const size = style.fontSize || "13px";
  const family = style.fontFamily || "sans-serif";
  return { body: size + " " + family, head: "600 " + size + " " + family };
}

export function textWidth(text: string, font: string): number {
  canvas ??= document.createElement("canvas").getContext("2d");
  if (canvas === null) {
    return text.length * 7;
  }
  canvas.font = font;
  return canvas.measureText(text).width;
}

export function summaryText(parts: Array<string | null | undefined>): string {
  return parts.filter((part) => part !== null && part !== undefined && part !== "").join(" · ");
}

export function problemLine(problem: { node: string | null; text: string } | null, node: string | null): string {
  if (problem === null) {
    return "";
  }
  return (problem.node === null || problem.node === node ? "" : "Upstream: ") + problem.text;
}
