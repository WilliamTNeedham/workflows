/// docs/web/geometry.md
import type { NodeRecord, Port, Tool } from "./protocol";

export const CARD_WIDTH = 184;
export const CARD_HEIGHT = 52;
export const MIN_ZOOM = 0.25;
export const MAX_ZOOM = 2.5;
export const FIT_ZOOM: readonly [number, number] = [0.75, 1];
export const FIT_MARGIN = 60;
export const WIRE_REACH = 36;
export const SNAP = 8;
export const DUPLICATE_OFFSET = 32;
export const PORT_HIT = 22;
export const CLICK_SLOP = 4;
export const STEP_GAP = 64;

export interface Point {
  x: number;
  y: number;
}

export interface View {
  x: number;
  y: number;
  k: number;
}

export interface Size {
  width: number;
  height: number;
}

export function portOffset(count: number, index: number): number {
  return (CARD_HEIGHT / (count + 1)) * (index + 1);
}

export function portPoint(node: NodeRecord, tool: Tool, port: string, incoming: boolean): Point | null {
  const ports: Port[] = incoming ? tool.inputs : tool.outputs;
  const index = ports.findIndex((candidate) => candidate.name === port);
  if (index < 0) {
    return null;
  }
  return { x: node.x + (incoming ? 0 : CARD_WIDTH), y: node.y + portOffset(ports.length, index) };
}

export function wirePath(from: Point, to: Point): string {
  const reach = Math.max(Math.abs(to.x - from.x) * 0.5, WIRE_REACH);
  return (
    "M" + from.x + " " + from.y + " C" + (from.x + reach) + " " + from.y + " " + (to.x - reach) + " " + to.y + " " + to.x + " " + to.y
  );
}

export function clampZoom(k: number): number {
  return Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, k));
}

export function fitView(nodes: readonly NodeRecord[], size: Size): View {
  if (nodes.length === 0 || size.width <= 0 || size.height <= 0) {
    return { x: size.width / 2, y: size.height / 2, k: 1 };
  }
  const left = Math.min(...nodes.map((node) => node.x));
  const top = Math.min(...nodes.map((node) => node.y));
  const right = Math.max(...nodes.map((node) => node.x + CARD_WIDTH));
  const bottom = Math.max(...nodes.map((node) => node.y + CARD_HEIGHT));
  const wanted = Math.min((size.width - FIT_MARGIN * 2) / (right - left), (size.height - FIT_MARGIN * 2) / (bottom - top));
  const k = Math.min(FIT_ZOOM[1], Math.max(FIT_ZOOM[0], wanted));
  const fitsX = (right - left) * k <= size.width - FIT_MARGIN * 2;
  const fitsY = (bottom - top) * k <= size.height - FIT_MARGIN * 2;
  return {
    k,
    x: fitsX ? (size.width - (right - left) * k) / 2 - left * k : FIT_MARGIN - left * k,
    y: fitsY ? (size.height - (bottom - top) * k) / 2 - top * k : FIT_MARGIN - top * k,
  };
}

export function snap(value: number): number {
  return Math.round(value / SNAP) * SNAP;
}

export function toWorld(view: View, point: Point): Point {
  return { x: (point.x - view.x) / view.k, y: (point.y - view.y) / view.k };
}

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

export function boxOf(a: Point, b: Point): Box {
  return { left: Math.min(a.x, b.x), top: Math.min(a.y, b.y), right: Math.max(a.x, b.x), bottom: Math.max(a.y, b.y) };
}

export function touches(box: Box, node: NodeRecord): boolean {
  return node.x < box.right && node.x + CARD_WIDTH > box.left && node.y < box.bottom && node.y + CARD_HEIGHT > box.top;
}

export function centreView(view: View, size: Size, point: Point): View {
  return { k: view.k, x: size.width / 2 - point.x * view.k, y: size.height / 2 - point.y * view.k };
}

export function revealView(view: View, size: Size, node: NodeRecord): View {
  const left = node.x * view.k + view.x;
  const top = node.y * view.k + view.y;
  const margin = FIT_MARGIN;
  const width = CARD_WIDTH * view.k;
  const height = CARD_HEIGHT * view.k;
  const dx = left < margin ? margin - left : left + width > size.width - margin ? size.width - margin - left - width : 0;
  const dy = top < margin ? margin - top : top + height > size.height - margin ? size.height - margin - top - height : 0;
  return dx === 0 && dy === 0 ? view : { ...view, x: view.x + dx, y: view.y + dy };
}

export function zoomAt(view: View, anchor: Point, k: number): View {
  const next = clampZoom(k);
  const ratio = next / view.k;
  return { k: next, x: anchor.x - (anchor.x - view.x) * ratio, y: anchor.y - (anchor.y - view.y) * ratio };
}
