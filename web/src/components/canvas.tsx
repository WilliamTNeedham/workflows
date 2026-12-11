/// docs/web/components/canvas.md
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent, type KeyboardEvent, type MouseEvent, type PointerEvent } from "react";
import { useAppState, useController } from "../store-react";
import {
  CARD_HEIGHT,
  CARD_WIDTH,
  CLICK_SLOP,
  PORT_HIT,
  boxOf,
  clampZoom,
  fitView,
  portPoint,
  snap,
  toWorld,
  touches,
  zoomAt,
  type Point,
  type View,
} from "../geometry";
import { count } from "../format";
import { cardRows, emptyRows, wireRows } from "../menu-rows";
import type { ConnectionRecord, NodeRecord, NodeRun, Tool } from "../protocol";
import { connectionKey, disconnect, wouldLoop } from "../workflow";
import { ContextMenu, type MenuRow } from "./context-menu";
import { NodeCard } from "./node-card";
import { Wires, type Pending } from "./wires";
import "../canvas.css";

export const TOOL_MIME = "application/x-workflow-tool";
const ZOOM_SPEED = 0.0015;
const ZOOM_EASE = 0.25;
const ZOOM_EPSILON = 0.001;
const GLIDE_MS = 220;
const LINE_HEIGHT = 16;
const EMPTY_TITLE = "Drag tools here to start";
const EMPTY_HINT = "Pick them from the Tools panel, or double-click one to add it.";

interface Anchor {
  node: string;
  port: string;
  side: "out" | "in";
}

type Gesture =
  | { kind: "pan"; start: Point; origin: View; moved: boolean; button: number }
  | { kind: "cards"; start: Point; ids: ReadonlySet<string>; base: Point; scale: number; moved: boolean; collapse: string | null }
  | { kind: "box"; start: Point; base: ReadonlySet<string>; moved: boolean }
  | { kind: "wire"; anchor: Anchor; replacing: ConnectionRecord | null };

interface Linking {
  pending: Pending;
  origin: Anchor;
  hot: Anchor | null;
  blocked: ReadonlySet<string>;
  replacing: ConnectionRecord | null;
}

interface Offset {
  dx: number;
  dy: number;
}

interface MenuState {
  x: number;
  y: number;
  label: string;
  rows: MenuRow[];
}

function runDetail(run: NodeRun | undefined, tool: Tool | undefined, note: string): string {
  if (tool === undefined) {
    return "";
  }
  const idle = note !== "" ? tool.label : tool.category;
  if (run === undefined) {
    return idle;
  }
  const names = tool.outputs.length > 0 ? tool.outputs.map((port) => port.name) : Object.keys(run.ports);
  const rows = names.map((name) => run.ports[name]?.rows).filter((value): value is number => value !== undefined);
  return rows.length === 0 ? idle : rows.map(count).join(" / ") + " rows" + (run.reused ? " · reused" : "");
}

function ease(t: number): number {
  return 1 - Math.pow(1 - t, 3);
}

export function Canvas() {
  const controller = useController();
  const workflow = useAppState((state) => state.doc.workflow);
  const tools = useAppState((state) => state.tools);
  const selection = useAppState((state) => state.selection);
  const wire = useAppState((state) => state.wire);
  const view = useAppState((state) => state.view);
  const fit = useAppState((state) => state.fit);
  const result = useAppState((state) => state.run.result);
  const size = useAppState((state) => state.canvas);
  const frame = useRef<HTMLDivElement>(null);
  const [offset, setOffset] = useState<Offset>({ dx: 0, dy: 0 });
  const [dragging, setDragging] = useState<ReadonlySet<string>>(new Set());
  const [marquee, setMarquee] = useState<{ a: Point; b: Point } | null>(null);
  const [marked, setMarked] = useState<ReadonlySet<string> | null>(null);
  const [linking, setLinking] = useState<Linking | null>(null);
  const [menu, setMenu] = useState<MenuState | null>(null);
  const [mode, setMode] = useState("");
  const gesture = useRef<Gesture | null>(null);
  const viewRef = useRef(view);
  const zoom = useRef({ k: view.k, anchor: { x: 0, y: 0 }, frame: 0 });
  const glide = useRef(0);
  const handled = useRef(0);
  const live = useRef<{ offset: Offset; marked: ReadonlySet<string> | null; hot: Anchor | null }>({ offset: { dx: 0, dy: 0 }, marked: null, hot: null });
  viewRef.current = view;

  const positions = useMemo(() => new Map(workflow.nodes.map((node) => [node.id, node])), [workflow]);

  const local = (event: { clientX: number; clientY: number }): Point => {
    const box = frame.current?.getBoundingClientRect();
    return { x: event.clientX - (box?.left ?? 0), y: event.clientY - (box?.top ?? 0) };
  };
  const worldOf = (event: { clientX: number; clientY: number }): Point => toWorld(viewRef.current, local(event));

  const stopMotion = useCallback(() => {
    cancelAnimationFrame(zoom.current.frame);
    zoom.current.frame = 0;
    cancelAnimationFrame(glide.current);
    glide.current = 0;
  }, []);

  const flyTo = useCallback(
    (target: View) => {
      stopMotion();
      const from = viewRef.current;
      const began = performance.now();
      const step = (now: number) => {
        const t = Math.min(1, (now - began) / GLIDE_MS);
        const e = ease(t);
        controller.setView({ x: from.x + (target.x - from.x) * e, y: from.y + (target.y - from.y) * e, k: from.k + (target.k - from.k) * e });
        glide.current = t < 1 ? requestAnimationFrame(step) : 0;
      };
      glide.current = requestAnimationFrame(step);
    },
    [controller, stopMotion],
  );

  useEffect(() => {
    const element = frame.current;
    if (element === null) {
      return;
    }
    const watcher = new ResizeObserver(() => controller.setCanvasSize({ width: element.clientWidth, height: element.clientHeight }));
    watcher.observe(element);
    return () => watcher.disconnect();
  }, [controller]);

  useEffect(() => {
    if (handled.current !== fit && size.width > 0) {
      handled.current = fit;
      flyTo(fitView(controller.store.getState().doc.workflow.nodes, size));
    }
  }, [fit, size, controller, flyTo]);

  useEffect(() => stopMotion, [stopMotion]);

  const animateZoom = useCallback(() => {
    const current = viewRef.current;
    const goal = zoom.current;
    const k = current.k + (goal.k - current.k) * ZOOM_EASE;
    const done = Math.abs(goal.k - k) < ZOOM_EPSILON;
    controller.setView(zoomAt(current, goal.anchor, done ? goal.k : k));
    goal.frame = done ? 0 : requestAnimationFrame(animateZoom);
  }, [controller]);

  useEffect(() => {
    const element = frame.current;
    if (element === null) {
      return;
    }
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const box = element.getBoundingClientRect();
      if (event.ctrlKey || event.metaKey) {
        const goal = zoom.current;
        cancelAnimationFrame(glide.current);
        glide.current = 0;
        if (goal.frame === 0) {
          goal.k = viewRef.current.k;
        }
        goal.k = clampZoom(goal.k * Math.exp(-event.deltaY * ZOOM_SPEED));
        goal.anchor = { x: event.clientX - box.left, y: event.clientY - box.top };
        if (goal.frame === 0) {
          goal.frame = requestAnimationFrame(animateZoom);
        }
        return;
      }
      const unit = event.deltaMode === 1 ? LINE_HEIGHT : 1;
      const sideways = event.shiftKey && event.deltaX === 0;
      const current = viewRef.current;
      controller.setView({
        ...current,
        x: current.x - (sideways ? event.deltaY : event.deltaX) * unit,
        y: current.y - (sideways ? 0 : event.deltaY) * unit,
      });
    };
    element.addEventListener("wheel", onWheel, { passive: false });
    return () => element.removeEventListener("wheel", onWheel);
  }, [animateZoom, controller]);

  const blockedFor = (anchor: Anchor, replacing: ConnectionRecord | null): Set<string> => {
    const base = replacing === null ? workflow : disconnect(workflow, replacing);
    const blocked = new Set<string>();
    for (const node of base.nodes) {
      const loops = anchor.side === "out" ? wouldLoop(base, anchor.node, node.id) : wouldLoop(base, node.id, anchor.node);
      if (loops) {
        blocked.add(node.id);
      }
    }
    return blocked;
  };

  const anchorPoint = (anchor: Anchor): Point | null => {
    const node = positions.get(anchor.node);
    const tool = node ? tools.get(node.tool) : undefined;
    return node && tool ? portPoint(node, tool, anchor.port, anchor.side === "in") : null;
  };

  const beginLink = (anchor: Anchor, replacing: ConnectionRecord | null, event: PointerEvent) => {
    const point = anchorPoint(anchor);
    if (point === null) {
      return;
    }
    const blocked = blockedFor(anchor, replacing);
    gesture.current = { kind: "wire", anchor, replacing };
    setLinking({ pending: { anchor: point, tip: worldOf(event), fromSide: anchor.side }, origin: anchor, hot: null, blocked, replacing });
    setMode("wire-" + anchor.side);
    frame.current?.setPointerCapture(event.pointerId);
  };

  const aimAt = (world: Point, anchor: Anchor): Anchor | null => {
    const wanted = anchor.side === "out" ? "in" : "out";
    const reach = PORT_HIT / viewRef.current.k;
    let best: Anchor | null = null;
    let nearest = Infinity;
    for (const node of workflow.nodes) {
      const tool = tools.get(node.tool);
      if (tool === undefined) {
        continue;
      }
      const inside = world.x >= node.x && world.x <= node.x + CARD_WIDTH && world.y >= node.y && world.y <= node.y + CARD_HEIGHT;
      for (const port of wanted === "in" ? tool.inputs : tool.outputs) {
        const point = portPoint(node, tool, port.name, wanted === "in");
        const distance = point === null ? Infinity : Math.hypot(point.x - world.x, point.y - world.y);
        if ((distance <= reach || inside) && distance < nearest) {
          nearest = distance;
          best = { node: node.id, port: port.name, side: wanted };
        }
      }
    }
    return best;
  };

  const openMenu = (x: number, y: number, label: string, rows: MenuRow[]) => setMenu({ x, y, label, rows });
  const closeMenu = useCallback(() => {
    setMenu(null);
    frame.current?.focus({ preventScroll: true });
  }, []);

  const chooseOnly = (id: string) => {
    if (!controller.store.getState().selection.has(id)) {
      controller.select([id]);
    }
  };

  const onPointerDown = (event: PointerEvent) => {
    if (menu !== null) {
      return;
    }
    const target = event.target instanceof Element ? event.target : null;
    if (target === null || event.button === 2) {
      return;
    }
    stopMotion();
    frame.current?.focus({ preventScroll: true });
    const toggle = event.shiftKey || event.ctrlKey || event.metaKey;
    const more = target.closest("[data-more]");
    const card = target.closest<HTMLElement>("[data-node]");
    if (more !== null && card !== null && event.button === 0) {
      const id = card.dataset["node"] ?? "";
      chooseOnly(id);
      const box = more.getBoundingClientRect();
      openMenu(box.left, box.bottom + 4, "Tool actions", cardRows(id, controller.store.getState(), controller));
      event.preventDefault();
      return;
    }
    const port = target.closest<HTMLElement>("[data-port]");
    const selected = controller.store.getState().wire;
    if (port !== null && event.button === 0) {
      const here: Anchor = { node: port.dataset["owner"] ?? "", port: port.dataset["port"] ?? "", side: port.dataset["side"] === "in" ? "in" : "out" };
      const holds = selected !== null && (here.side === "in" ? here.node === selected.to && here.port === selected.to_port : here.node === selected.from && here.port === selected.from_port);
      if (selected !== null && holds) {
        beginLink(here.side === "in" ? { node: selected.from, port: selected.from_port, side: "out" } : { node: selected.to, port: selected.to_port, side: "in" }, selected, event);
      } else {
        beginLink(here, null, event);
      }
      return;
    }
    const handle = target.closest<HTMLElement>("[data-handle]");
    if (handle !== null && selected !== null && event.button === 0) {
      const anchor: Anchor =
        handle.dataset["handle"] === "to"
          ? { node: selected.from, port: selected.from_port, side: "out" }
          : { node: selected.to, port: selected.to_port, side: "in" };
      beginLink(anchor, selected, event);
      return;
    }
    const strand = target.closest<HTMLElement>("[data-wire]");
    if (strand !== null && event.button === 0) {
      const found = workflow.connections.find((connection) => connectionKey(connection) === strand.dataset["wire"]);
      controller.selectWire(found ?? null);
      return;
    }
    if (card !== null && event.button === 0) {
      const id = card.dataset["node"] ?? "";
      const current = controller.store.getState().selection;
      let ids = current;
      let collapse: string | null = null;
      if (toggle) {
        const next = new Set(current);
        if (next.has(id)) next.delete(id);
        else next.add(id);
        controller.select(next);
        if (!next.has(id)) {
          return;
        }
        ids = next;
      } else if (!current.has(id)) {
        ids = new Set([id]);
        controller.select(ids);
      } else if (current.size > 1) {
        collapse = id;
      }
      const node = positions.get(id);
      gesture.current = {
        kind: "cards",
        start: { x: event.clientX, y: event.clientY },
        ids,
        base: { x: node?.x ?? 0, y: node?.y ?? 0 },
        scale: viewRef.current.k,
        moved: false,
        collapse,
      };
      frame.current?.setPointerCapture(event.pointerId);
      return;
    }
    if (event.button === 1 || (event.button === 0 && !toggle)) {
      gesture.current = { kind: "pan", start: { x: event.clientX, y: event.clientY }, origin: viewRef.current, moved: false, button: event.button };
      frame.current?.setPointerCapture(event.pointerId);
      event.preventDefault();
      return;
    }
    if (event.button === 0) {
      gesture.current = { kind: "box", start: local(event), base: controller.store.getState().selection, moved: false };
      frame.current?.setPointerCapture(event.pointerId);
    }
  };

  const onPointerMove = (event: PointerEvent) => {
    const current = gesture.current;
    if (current === null) {
      controller.setPointer(worldOf(event));
      return;
    }
    if (current.kind === "wire") {
      const tip = worldOf(event);
      const hot = aimAt(tip, current.anchor);
      const snapped = hot === null ? null : anchorPoint(hot);
      live.current.hot = hot;
      setLinking((previous) =>
        previous === null ? previous : { ...previous, hot, pending: { ...previous.pending, tip: snapped ?? tip } },
      );
      return;
    }
    const dx = event.clientX - current.start.x;
    const dy = event.clientY - current.start.y;
    if (current.kind === "box") {
      const here = local(event);
      const moved = current.moved || Math.hypot(here.x - current.start.x, here.y - current.start.y) >= CLICK_SLOP;
      current.moved = moved;
      if (moved) {
        const view = viewRef.current;
        const box = boxOf(toWorld(view, current.start), toWorld(view, here));
        const hits = workflow.nodes.filter((node) => touches(box, node)).map((node) => node.id);
        const next = new Set([...current.base, ...hits]);
        live.current.marked = next;
        setMarquee({ a: current.start, b: here });
        setMarked(next);
      }
      return;
    }
    if (!current.moved && Math.hypot(dx, dy) < CLICK_SLOP) {
      return;
    }
    current.moved = true;
    if (current.kind === "pan") {
      controller.setView({ ...current.origin, x: current.origin.x + dx, y: current.origin.y + dy });
      setMode("pan");
    } else {
      const next = {
        dx: snap(current.base.x + dx / current.scale) - current.base.x,
        dy: snap(current.base.y + dy / current.scale) - current.base.y,
      };
      live.current.offset = next;
      setDragging(current.ids);
      setOffset(next);
    }
  };

  const reset = () => {
    gesture.current = null;
    live.current = { offset: { dx: 0, dy: 0 }, marked: null, hot: null };
    setDragging(new Set());
    setOffset({ dx: 0, dy: 0 });
    setMarquee(null);
    setMarked(null);
    setLinking(null);
    setMode("");
  };

  const onPointerUp = (event: PointerEvent) => {
    const current = gesture.current;
    if (current === null) {
      return;
    }
    if (frame.current?.hasPointerCapture(event.pointerId)) {
      frame.current.releasePointerCapture(event.pointerId);
    }
    if (current.kind === "pan" && !current.moved && current.button === 0) {
      controller.select([]);
    } else if (current.kind === "cards") {
      if (current.moved) {
        controller.moveSelected(live.current.offset.dx, live.current.offset.dy, current.ids);
      } else if (current.collapse !== null) {
        controller.select([current.collapse]);
      }
    } else if (current.kind === "box" && current.moved && live.current.marked !== null) {
      controller.select(live.current.marked);
    } else if (current.kind === "wire" && live.current.hot !== null) {
      const hot = live.current.hot;
      const origin = current.anchor;
      const connection: ConnectionRecord =
        origin.side === "out"
          ? { from: origin.node, from_port: origin.port, to: hot.node, to_port: hot.port }
          : { from: hot.node, from_port: hot.port, to: origin.node, to_port: origin.port };
      controller.connectPorts(connection, current.replacing);
    }
    reset();
  };

  const onContextMenu = (event: MouseEvent) => {
    event.preventDefault();
    const target = event.target instanceof Element ? event.target : null;
    const state = controller.store.getState();
    const card = target?.closest<HTMLElement>("[data-node]");
    const strand = target?.closest<HTMLElement>("[data-wire]");
    const world = worldOf(event);
    if (card) {
      const id = card.dataset["node"] ?? "";
      chooseOnly(id);
      openMenu(event.clientX, event.clientY, "Tool actions", cardRows(id, controller.store.getState(), controller));
    } else if (strand) {
      const found = state.doc.workflow.connections.find((connection) => connectionKey(connection) === strand.dataset["wire"]);
      controller.selectWire(found ?? null);
      openMenu(event.clientX, event.clientY, "Connection actions", wireRows(controller.store.getState(), controller));
    } else {
      openMenu(event.clientX, event.clientY, "Canvas actions", emptyRows(world, state, controller));
    }
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape" && gesture.current !== null) {
      event.stopPropagation();
      reset();
    }
  };

  const onDrop = (event: DragEvent) => {
    const key = event.dataTransfer.getData(TOOL_MIME);
    if (!key) {
      return;
    }
    event.preventDefault();
    const world = worldOf(event);
    controller.addTool(key, snap(world.x - CARD_WIDTH / 2), snap(world.y - CARD_HEIGHT / 2));
    frame.current?.focus({ preventScroll: true });
  };

  const shown = (id: string) => selection.has(id) || (marked?.has(id) ?? false);
  return (
    <div
      ref={frame}
      className="canvas"
      data-canvas=""
      data-mode={mode}
      data-wiring={linking?.origin.side === "out" ? "out" : linking?.origin.side === "in" ? "in" : undefined}
      tabIndex={0}
      role="application"
      aria-label="Workflow canvas"
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={reset}
      onPointerLeave={() => controller.setPointer(null)}
      onContextMenu={onContextMenu}
      onKeyDown={onKeyDown}
      onDragOver={(event) => {
        event.preventDefault();
        event.dataTransfer.dropEffect = "copy";
      }}
      onDrop={onDrop}
    >
      <div className="canvas-world" style={{ transform: "translate(" + view.x + "px, " + view.y + "px) scale(" + view.k + ")" }}>
        <Wires
          connections={workflow.connections}
          nodes={positions}
          tools={tools}
          moved={dragging}
          dx={offset.dx}
          dy={offset.dy}
          selected={wire}
          hidden={linking?.replacing ?? null}
          pending={linking?.pending ?? null}
        />
        {workflow.nodes.map((node: NodeRecord) => {
          const tool = tools.get(node.tool);
          const run = result?.nodes[node.id];
          return (
            <NodeCard
              key={node.id}
              node={node}
              tool={tool}
              selected={shown(node.id)}
              failed={run?.failed ?? false}
              detail={runDetail(run, tool, node.note)}
              dx={dragging.has(node.id) ? offset.dx : 0}
              dy={dragging.has(node.id) ? offset.dy : 0}
              dragging={dragging.has(node.id)}
              blocked={linking?.blocked.has(node.id) ?? false}
              hot={linking?.hot?.node === node.id ? linking.hot.side + ":" + linking.hot.port : null}
              denied={linking?.hot?.node === node.id && linking.blocked.has(node.id)}
              origin={linking?.origin.node === node.id ? linking.origin.side + ":" + linking.origin.port : null}
            />
          );
        })}
      </div>
      {marquee ? (
        <div
          className="marquee"
          style={{
            left: Math.min(marquee.a.x, marquee.b.x),
            top: Math.min(marquee.a.y, marquee.b.y),
            width: Math.abs(marquee.a.x - marquee.b.x),
            height: Math.abs(marquee.a.y - marquee.b.y),
          }}
        />
      ) : null}
      {workflow.nodes.length === 0 ? (
        <div className="canvas-hint">
          <strong>{EMPTY_TITLE}</strong>
          <span>{EMPTY_HINT}</span>
        </div>
      ) : null}
      {menu !== null ? <ContextMenu x={menu.x} y={menu.y} label={menu.label} rows={menu.rows} onClose={closeMenu} /> : null}
    </div>
  );
}
