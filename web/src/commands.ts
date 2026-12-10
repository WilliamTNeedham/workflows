/// docs/web/commands.md
import type { Controller } from "./controller";
import type { IconName } from "./icons";
import { canRedo, canUndo, type AppState } from "./store";

export type CommandId =
  | "new"
  | "open"
  | "save"
  | "saveAs"
  | "exportFabric"
  | "exit"
  | "undo"
  | "redo"
  | "cut"
  | "copy"
  | "paste"
  | "duplicate"
  | "delete"
  | "rename"
  | "selectAll"
  | "fit"
  | "run"
  | "runTo"
  | "clearCache";

export interface Chord {
  key: string;
  ctrl?: boolean;
  shift?: boolean;
}

export interface Command {
  label: string;
  icon: IconName | null;
  scope: "window" | "canvas";
  chords: readonly Chord[];
  enabled: (state: AppState) => boolean;
  run: (controller: Controller) => void;
}

const always = () => true;
const hasTarget = (state: AppState) => state.selection.size > 0 || state.wire !== null;
const hasSelection = (state: AppState) => state.selection.size > 0;

export const COMMANDS: Readonly<Record<CommandId, Command>> = {
  new: { label: "New", icon: "new", scope: "window", chords: [{ key: "n", ctrl: true }], enabled: always, run: (c) => void c.newDocument() },
  open: { label: "Open…", icon: "open", scope: "window", chords: [{ key: "o", ctrl: true }], enabled: always, run: (c) => void c.openDocument() },
  save: { label: "Save", icon: "save", scope: "window", chords: [{ key: "s", ctrl: true }], enabled: always, run: (c) => void c.saveDocument() },
  saveAs: {
    label: "Save as…",
    icon: "save",
    scope: "window",
    chords: [{ key: "s", ctrl: true, shift: true }],
    enabled: always,
    run: (c) => void c.saveDocumentAs(),
  },
  exportFabric: { label: "Export to Fabric…", icon: "export", scope: "window", chords: [], enabled: always, run: (c) => void c.exportFabric() },
  exit: { label: "Exit", icon: "dismiss", scope: "window", chords: [{ key: "q", ctrl: true }], enabled: always, run: (c) => void c.closeWindow() },
  undo: { label: "Undo", icon: "undo", scope: "window", chords: [{ key: "z", ctrl: true }], enabled: canUndo, run: (c) => c.undo() },
  redo: {
    label: "Redo",
    icon: "redo",
    scope: "window",
    chords: [
      { key: "y", ctrl: true },
      { key: "z", ctrl: true, shift: true },
    ],
    enabled: canRedo,
    run: (c) => c.redo(),
  },
  cut: { label: "Cut", icon: "cut", scope: "canvas", chords: [{ key: "x", ctrl: true }], enabled: hasSelection, run: (c) => void c.cutSelection() },
  copy: { label: "Copy", icon: "copy", scope: "canvas", chords: [{ key: "c", ctrl: true }], enabled: hasSelection, run: (c) => void c.copySelection() },
  paste: { label: "Paste", icon: "paste", scope: "canvas", chords: [{ key: "v", ctrl: true }], enabled: always, run: (c) => void c.paste() },
  duplicate: {
    label: "Duplicate",
    icon: "duplicate",
    scope: "canvas",
    chords: [{ key: "d", ctrl: true }],
    enabled: hasSelection,
    run: (c) => void c.duplicateSelection(),
  },
  delete: {
    label: "Delete",
    icon: "remove",
    scope: "canvas",
    chords: [{ key: "Delete" }, { key: "Backspace" }],
    enabled: hasTarget,
    run: (c) => c.deleteSelection(),
  },
  rename: { label: "Rename…", icon: "rename", scope: "canvas", chords: [{ key: "F2" }], enabled: (s) => s.selection.size === 1, run: (c) => c.requestRename() },
  selectAll: {
    label: "Select all",
    icon: "selectAll",
    scope: "canvas",
    chords: [{ key: "a", ctrl: true }],
    enabled: (s) => s.doc.workflow.nodes.length > 0,
    run: (c) => c.selectAll(),
  },
  fit: { label: "Zoom to fit", icon: "fit", scope: "canvas", chords: [{ key: "0", ctrl: true }], enabled: always, run: (c) => c.requestFit() },
  run: {
    label: "Run",
    icon: "run",
    scope: "window",
    chords: [{ key: "F5" }, { key: "r", ctrl: true }],
    enabled: (s) => !s.run.running,
    run: (c) => void c.run(null),
  },
  runTo: {
    label: "Run to here",
    icon: "runTo",
    scope: "window",
    chords: [{ key: "F5", shift: true }],
    enabled: (s) => !s.run.running && s.selection.size === 1,
    run: (c) => c.runSelected(),
  },
  clearCache: { label: "Clear cached results", icon: "remove", scope: "window", chords: [], enabled: always, run: (c) => void c.clearCache() },
};

export function chordText(chord: Chord): string {
  const key = chord.key.length === 1 ? chord.key.toUpperCase() : chord.key;
  return (chord.ctrl ? "Ctrl+" : "") + (chord.shift ? "Shift+" : "") + key;
}

export function hintOf(id: CommandId): string {
  const first = COMMANDS[id].chords[0];
  return first === undefined ? "" : chordText(first);
}

function matches(chord: Chord, event: KeyboardEvent): boolean {
  const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
  return key === chord.key && (event.ctrlKey || event.metaKey) === (chord.ctrl === true) && event.shiftKey === (chord.shift === true) && !event.altKey;
}

export function commandFor(event: KeyboardEvent, inCanvas: boolean, typing: boolean): CommandId | null {
  for (const id of Object.keys(COMMANDS) as CommandId[]) {
    const command = COMMANDS[id];
    if (!command.chords.some((chord) => matches(chord, event))) {
      continue;
    }
    const editing = id === "undo" || id === "redo";
    if (command.scope === "canvas" ? inCanvas && !typing : !(typing && editing)) {
      return id;
    }
  }
  return null;
}
