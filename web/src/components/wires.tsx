/// docs/web/components/wires.md
import { memo } from "react";
import { portPoint, wirePath, type Point } from "../geometry";
import type { ConnectionRecord, NodeRecord } from "../protocol";
import type { ToolIndex } from "../workflow";
import { connectionKey, sameConnection } from "../workflow";

export interface Pending {
  anchor: Point;
  tip: Point;
  fromSide: "out" | "in";
}

export interface WiresProps {
  connections: readonly ConnectionRecord[];
  nodes: ReadonlyMap<string, NodeRecord>;
  tools: ToolIndex;
  moved: ReadonlySet<string>;
  dx: number;
  dy: number;
  selected: ConnectionRecord | null;
  hidden: ConnectionRecord | null;
  pending: Pending | null;
}

interface Drawn {
  key: string;
  connection: ConnectionRecord;
  path: string;
  start: Point;
  end: Point;
}

function place(node: NodeRecord, moved: ReadonlySet<string>, dx: number, dy: number): NodeRecord {
  return moved.has(node.id) ? { ...node, x: node.x + dx, y: node.y + dy } : node;
}

function draw(props: WiresProps): Drawn[] {
  const drawn: Drawn[] = [];
  for (const connection of props.connections) {
    if (props.hidden !== null && sameConnection(connection, props.hidden)) {
      continue;
    }
    const from = props.nodes.get(connection.from);
    const to = props.nodes.get(connection.to);
    const fromTool = from ? props.tools.get(from.tool) : undefined;
    const toTool = to ? props.tools.get(to.tool) : undefined;
    if (!from || !to || !fromTool || !toTool) {
      continue;
    }
    const start = portPoint(place(from, props.moved, props.dx, props.dy), fromTool, connection.from_port, false);
    const end = portPoint(place(to, props.moved, props.dx, props.dy), toTool, connection.to_port, true);
    if (start && end) {
      drawn.push({ key: connectionKey(connection), connection, path: wirePath(start, end), start, end });
    }
  }
  return drawn;
}

function Layer(props: WiresProps) {
  const drawn = draw(props);
  const chosen = drawn.find((wire) => props.selected !== null && sameConnection(wire.connection, props.selected));
  const ordered = chosen === undefined ? drawn : [...drawn.filter((wire) => wire !== chosen), chosen];
  const pending = props.pending;
  return (
    <svg className="wires" width="1" height="1">
      {ordered.map((wire) => (
        <g key={wire.key} className={wire === chosen ? "wire selected" : "wire"} data-wire={wire.key}>
          <path className="wire-hit" d={wire.path} />
          <path className="wire-line" d={wire.path} />
        </g>
      ))}
      {chosen ? (
        <>
          <circle className="wire-handle" data-handle="from" cx={chosen.start.x} cy={chosen.start.y} r={6} />
          <circle className="wire-handle" data-handle="to" cx={chosen.end.x} cy={chosen.end.y} r={6} />
        </>
      ) : null}
      {pending ? (
        <path className="wire-pending" d={pending.fromSide === "out" ? wirePath(pending.anchor, pending.tip) : wirePath(pending.tip, pending.anchor)} />
      ) : null}
    </svg>
  );
}

export const Wires = memo(Layer);
