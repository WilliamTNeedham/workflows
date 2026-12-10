/// docs/web/node-config.md
import type { NodeRecord, Setting, Tool, Workflow } from "./protocol";

export type Row = Record<string, unknown>;

export interface NodeChange {
  note?: string;
  config?: Row;
}

export function resolvedConfig(node: NodeRecord, tool: Tool): Row {
  return { ...Object.fromEntries(tool.settings.map((setting) => [setting.key, setting.initial])), ...node.config };
}

function holds(condition: [string, string | string[]] | null, config: Row): boolean {
  if (condition === null) {
    return true;
  }
  const [key, expected] = condition;
  return Array.isArray(expected) ? expected.includes(config[key] as string) : config[key] === expected;
}

export function visible(setting: Setting, config: Row): boolean {
  return holds(setting.visible_when, config) && holds(setting.also_when, config);
}

export function updateNode(workflow: Workflow, id: string, change: NodeChange): Workflow {
  const found = workflow.nodes.some((node) => node.id === id);
  if (!found) {
    return workflow;
  }
  return {
    ...workflow,
    nodes: workflow.nodes.map((node) =>
      node.id === id
        ? {
            ...node,
            note: change.note ?? node.note,
            config: change.config === undefined ? node.config : { ...node.config, ...change.config },
          }
        : node,
    ),
  };
}

export function blankRow(columns: Setting[]): Row {
  return Object.fromEntries(columns.map((column) => [column.key, structuredClone(column.initial)]));
}

export function textOf(value: unknown): string {
  return value === null || value === undefined ? "" : String(value);
}

export function rowsOf(value: unknown): Row[] {
  return Array.isArray(value) ? (value as Row[]) : [];
}
