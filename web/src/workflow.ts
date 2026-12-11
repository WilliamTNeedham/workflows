/// docs/web/workflow.md
import { CARD_HEIGHT, CARD_WIDTH, SNAP, STEP_GAP } from "./geometry";
import type { ConnectionRecord, NodeRecord, Registry, Tool, Workflow } from "./protocol";

export type ToolIndex = ReadonlyMap<string, Tool>;

export function indexTools(registry: Registry): ToolIndex {
  return new Map(registry.tools.map((tool) => [tool.key, tool]));
}

export function emptyWorkflow(name: string): Workflow {
  return { format: "workflow.workflow", version: 1, name, nodes: [], connections: [] };
}

export function nodeById(workflow: Workflow, id: string | null): NodeRecord | undefined {
  return id === null ? undefined : workflow.nodes.find((node) => node.id === id);
}

export function titleOf(node: NodeRecord, tool: Tool | undefined): string {
  return node.note || tool?.label || node.tool;
}

export function nextId(workflow: Workflow): string {
  let highest = 0;
  for (const node of workflow.nodes) {
    if (/^n\d+$/.test(node.id)) {
      highest = Math.max(highest, Number(node.id.slice(1)));
    }
  }
  return "n" + (highest + 1);
}

export function initialConfig(tool: Tool): Record<string, unknown> {
  return Object.fromEntries(tool.settings.map((setting) => [setting.key, structuredClone(setting.initial)]));
}

export function addNode(workflow: Workflow, tool: Tool, x: number, y: number): { workflow: Workflow; id: string } {
  const id = nextId(workflow);
  const node: NodeRecord = { id, tool: tool.key, x, y, note: "", config: initialConfig(tool) };
  return { workflow: { ...workflow, nodes: [...workflow.nodes, node] }, id };
}

export function moveNodes(workflow: Workflow, ids: ReadonlySet<string>, dx: number, dy: number): Workflow {
  if (ids.size === 0 || (dx === 0 && dy === 0)) {
    return workflow;
  }
  return {
    ...workflow,
    nodes: workflow.nodes.map((node) => (ids.has(node.id) ? { ...node, x: node.x + dx, y: node.y + dy } : node)),
  };
}

export function incoming(workflow: Workflow, id: string): ConnectionRecord[] {
  return workflow.connections.filter((connection) => connection.to === id);
}

export function downstream(workflow: Workflow, id: string): Set<string> {
  const seen = new Set<string>();
  const pending = [id];
  while (pending.length > 0) {
    const current = pending.pop() as string;
    for (const connection of workflow.connections) {
      if (connection.from === current && !seen.has(connection.to)) {
        seen.add(connection.to);
        pending.push(connection.to);
      }
    }
  }
  return seen;
}

export function insertAfter(
  workflow: Workflow,
  nodeId: string,
  port: string,
  key: string,
  config: Record<string, unknown>,
  through: string,
  name = "",
): { workflow: Workflow; id: string } {
  const source = nodeById(workflow, nodeId);
  if (source === undefined) {
    return { workflow, id: "" };
  }
  const outgoing = workflow.connections.filter((connection) => connection.from === nodeId && connection.from_port === port);
  const shifted = new Set<string>();
  for (const connection of outgoing) {
    shifted.add(connection.to);
    downstream(workflow, connection.to).forEach((id) => shifted.add(id));
  }
  const id = nextId(workflow);
  const step: NodeRecord = { id, tool: key, x: source.x + CARD_WIDTH + STEP_GAP, y: source.y, note: name, config };
  const nodes = workflow.nodes.map((node) =>
    shifted.has(node.id) && node.x > source.x ? { ...node, x: node.x + CARD_WIDTH + STEP_GAP } : node,
  );
  const kept = workflow.connections.filter((connection) => !outgoing.includes(connection));
  const rewired = outgoing.map((connection) => ({ from: id, from_port: through, to: connection.to, to_port: connection.to_port }));
  const entry = { from: nodeId, from_port: port, to: id, to_port: "in" };
  return { workflow: { ...workflow, nodes: [...nodes, step], connections: [...kept, ...rewired, entry] }, id };
}

export type Failure = "invalid_connection" | "cycle";

export type Connected = { ok: true; workflow: Workflow } | { ok: false; failure: Failure };

export function sameConnection(a: ConnectionRecord, b: ConnectionRecord): boolean {
  return a.from === b.from && a.from_port === b.from_port && a.to === b.to && a.to_port === b.to_port;
}

export function connectionKey(connection: ConnectionRecord): string {
  return connection.from + "." + connection.from_port + ">" + connection.to + "." + connection.to_port;
}

export function wouldLoop(workflow: Workflow, from: string, to: string): boolean {
  return from === to || downstream(workflow, to).has(from);
}

export function connect(workflow: Workflow, connection: ConnectionRecord, exclusive: boolean): Connected {
  const known = new Set(workflow.nodes.map((node) => node.id));
  if (connection.from === connection.to || !known.has(connection.from) || !known.has(connection.to)) {
    return { ok: false, failure: "invalid_connection" };
  }
  if (workflow.connections.some((existing) => sameConnection(existing, connection))) {
    return { ok: true, workflow };
  }
  if (wouldLoop(workflow, connection.from, connection.to)) {
    return { ok: false, failure: "cycle" };
  }
  const kept = exclusive
    ? workflow.connections.filter((existing) => !(existing.to === connection.to && existing.to_port === connection.to_port))
    : workflow.connections;
  return { ok: true, workflow: { ...workflow, connections: [...kept, connection] } };
}

export function disconnect(workflow: Workflow, connection: ConnectionRecord): Workflow {
  return { ...workflow, connections: workflow.connections.filter((existing) => !sameConnection(existing, connection)) };
}

export function removeNodes(workflow: Workflow, ids: ReadonlySet<string>): Workflow {
  if (ids.size === 0) {
    return workflow;
  }
  return {
    ...workflow,
    nodes: workflow.nodes.filter((node) => !ids.has(node.id)),
    connections: workflow.connections.filter((connection) => !ids.has(connection.from) && !ids.has(connection.to)),
  };
}

export function leftTop(nodes: readonly NodeRecord[]): { x: number; y: number } {
  return { x: Math.min(...nodes.map((node) => node.x)), y: Math.min(...nodes.map((node) => node.y)) };
}

export function freeSpot(workflow: Workflow, x: number, y: number): { x: number; y: number } {
  const step = CARD_HEIGHT + SNAP * 2;
  let top = y;
  for (let attempt = 0; attempt < workflow.nodes.length + 1; attempt += 1) {
    const taken = workflow.nodes.some(
      (node) => node.x < x + CARD_WIDTH && node.x + CARD_WIDTH > x && node.y < top + CARD_HEIGHT && node.y + CARD_HEIGHT > top,
    );
    if (!taken) {
      break;
    }
    top += step;
  }
  return { x, y: top };
}
