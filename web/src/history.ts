/// docs/web/history.md
import type { Workflow } from "./protocol";

export const HISTORY_LIMIT = 200;
export const HISTORY_DELAY = 400;

export interface History {
  undo: readonly Workflow[];
  redo: readonly Workflow[];
  current: Workflow;
}

export function startHistory(workflow: Workflow): History {
  return { undo: [], redo: [], current: workflow };
}

export function sameWorkflow(a: Workflow, b: Workflow): boolean {
  return a === b || JSON.stringify(a) === JSON.stringify(b);
}

export function record(history: History, workflow: Workflow): History {
  if (sameWorkflow(history.current, workflow)) {
    return history;
  }
  const undo = [...history.undo, history.current];
  return { undo: undo.length > HISTORY_LIMIT ? undo.slice(undo.length - HISTORY_LIMIT) : undo, redo: [], current: workflow };
}

export function stepBack(history: History): History | null {
  const previous = history.undo[history.undo.length - 1];
  if (previous === undefined) {
    return null;
  }
  return { undo: history.undo.slice(0, -1), redo: [...history.redo, history.current], current: previous };
}

export function stepForward(history: History): History | null {
  const next = history.redo[history.redo.length - 1];
  if (next === undefined) {
    return null;
  }
  return { undo: [...history.undo, history.current], redo: history.redo.slice(0, -1), current: next };
}
