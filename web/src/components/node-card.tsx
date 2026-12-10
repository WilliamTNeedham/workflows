/// docs/web/components/node-card.md
import { memo, type CSSProperties } from "react";
import { CARD_HEIGHT, CARD_WIDTH, portOffset } from "../geometry";
import type { NodeRecord, Port, Tool } from "../protocol";
import { titleOf } from "../workflow";
import { Glyph } from "./glyph";
import { ToolTile } from "./tool-tile";

export interface NodeCardProps {
  node: NodeRecord;
  tool: Tool | undefined;
  selected: boolean;
  failed: boolean;
  detail: string;
  dx: number;
  dy: number;
  dragging: boolean;
  blocked: boolean;
  hot: string | null;
  denied: boolean;
  origin: string | null;
}

interface PortsProps {
  node: string;
  ports: Port[];
  side: "in" | "out";
  hot: string | null;
  denied: boolean;
  origin: string | null;
}

function Ports({ node, ports, side, hot, denied, origin }: PortsProps) {
  return (
    <>
      {ports.map((port, index) => {
        const classes = ["port", "port-" + side];
        const key = side + ":" + port.name;
        if (key === hot) classes.push(denied ? "hot denied" : "hot");
        if (key === origin) classes.push("origin");
        return (
          <span
            key={port.name}
            className={classes.join(" ")}
            style={{ top: portOffset(ports.length, index) }}
            data-port={port.name}
            data-side={side}
            data-owner={node}
            title={port.label}
          >
            {ports.length > 1 ? <span className="port-mark">{port.mark}</span> : null}
          </span>
        );
      })}
    </>
  );
}

function Card({ node, tool, selected, failed, detail, dx, dy, dragging, blocked, hot, denied, origin }: NodeCardProps) {
  const style: CSSProperties = {
    width: CARD_WIDTH,
    height: CARD_HEIGHT,
    transform: "translate(" + (node.x + dx) + "px, " + (node.y + dy) + "px)",
  };
  const classes = ["node-card"];
  if (selected) classes.push("selected");
  if (failed) classes.push("failed");
  if (dragging) classes.push("dragging");
  if (blocked) classes.push("blocked");
  if (tool !== undefined && tool.inputs.length > 1) classes.push("marked-in");
  if (tool !== undefined && tool.outputs.length > 1) classes.push("marked-out");
  return (
    <div className={classes.join(" ")} style={style} data-node={node.id} title={tool ? tool.label + " — " + tool.summary : node.tool}>
      {tool ? <ToolTile tool={tool} size={30} /> : <span className="tile" />}
      <span className="node-text">
        <span className="node-title">{titleOf(node, tool)}</span>
        <span className="node-detail">{failed ? "Failed" : detail}</span>
      </span>
      <button type="button" className="node-more" data-more="" tabIndex={-1} aria-label="Tool actions" title="Tool actions">
        <Glyph name="more" />
      </button>
      {tool ? <Ports node={node.id} ports={tool.inputs} side="in" hot={hot} denied={denied} origin={origin} /> : null}
      {tool ? <Ports node={node.id} ports={tool.outputs} side="out" hot={hot} denied={denied} origin={origin} /> : null}
    </div>
  );
}

export const NodeCard = memo(Card);
