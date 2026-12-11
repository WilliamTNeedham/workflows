/// docs/web/store.md
import type { Size, View } from "./geometry";
import { startHistory, type History } from "./history";
import type { ConnectionRecord, Frame, Hello, LogRecord, Problem, Registry, RunResult, Workflow } from "./protocol";
import { emptyWorkflow, type ToolIndex } from "./workflow";

export type ThemeName = "light" | "dark";
export type Phase = "connecting" | "ready" | "failed";
export type BottomTab = "data" | "messages" | "console";
export type ConsoleFilter = "all" | "info" | "warning" | "error";
export type NoticeTone = "info" | "success" | "danger";

export type Panel = "side" | "properties" | "bottom";

export interface Layout {
  side: number;
  properties: number;
  bottom: number;
  show: Record<Panel, boolean>;
}

export interface Document {
  workflow: Workflow;
  saved: Workflow;
  path: string | null;
  name: string;
}

export interface DataState {
  node: string | null;
  status: "idle" | "loading" | "ready" | "failed";
  full: boolean;
  frames: Record<string, Frame>;
  port: string | null;
  limit: number;
  problem: Problem | null;
}

export interface RunState {
  running: boolean;
  result: RunResult | null;
}

export interface Notice {
  id: number;
  tone: NoticeTone;
  text: string;
}

export interface AppState {
  phase: Phase;
  failure: Problem | null;
  hello: Hello | null;
  registry: Registry | null;
  tools: ToolIndex;
  theme: ThemeName;
  layout: Layout;
  doc: Document;
  selection: ReadonlySet<string>;
  wire: ConnectionRecord | null;
  history: History;
  pending: boolean;
  rename: number;
  view: View;
  fit: number;
  canvas: Size;
  data: DataState;
  run: RunState;
  messages: Problem[];
  bottomTab: BottomTab;
  notice: Notice | null;
  console: LogRecord[];
  consoleFilter: ConsoleFilter;
}

export const CONSOLE_LIMIT = 2000;

export const DEFAULT_LAYOUT: Layout = {
  side: 248,
  properties: 340,
  bottom: 300,
  show: { side: true, properties: true, bottom: true },
};
export const LAYOUT_LIMITS = {
  side: [180, 420],
  properties: [260, 640],
  bottom: [140, 640],
} as const;

export function isDirty(doc: Document): boolean {
  return doc.workflow !== doc.saved;
}

export function blankDocument(): Document {
  const workflow = emptyWorkflow("Untitled");
  return { workflow, saved: workflow, path: null, name: "Untitled" };
}

export function canUndo(state: Pick<AppState, "history" | "pending">): boolean {
  return state.pending || state.history.undo.length > 0;
}

export function canRedo(state: Pick<AppState, "history">): boolean {
  return state.history.redo.length > 0;
}

export function idleData(): DataState {
  return { node: null, status: "idle", full: false, frames: {}, port: null, limit: 0, problem: null };
}

export function initialState(): AppState {
  const doc = blankDocument();
  return {
    phase: "connecting",
    failure: null,
    hello: null,
    registry: null,
    tools: new Map(),
    theme: "light",
    layout: DEFAULT_LAYOUT,
    doc,
    selection: new Set(),
    wire: null,
    history: startHistory(doc.workflow),
    pending: false,
    rename: 0,
    view: { x: 0, y: 0, k: 1 },
    fit: 0,
    canvas: { width: 0, height: 0 },
    data: idleData(),
    run: { running: false, result: null },
    messages: [],
    bottomTab: "data",
    notice: null,
    console: [],
    consoleFilter: "info",
  };
}

type Listener = () => void;

export class Store {
  private state: AppState = initialState();
  private readonly listeners = new Set<Listener>();

  getState = (): AppState => this.state;

  subscribe = (listener: Listener): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  set(change: Partial<AppState>): void {
    this.state = { ...this.state, ...change };
    this.listeners.forEach((listener) => listener());
  }
}
