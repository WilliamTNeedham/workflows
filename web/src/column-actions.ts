/// docs/web/column-actions.md
import type { Condition, NodeRecord, Workflow } from "./protocol";
import { resolvedConfig, rowsOf, textOf, type Row } from "./node-config";
import { insertAfter, nodeById, type ToolIndex } from "./workflow";

export type ColumnRequest =
  | { kind: "sort"; field: string; descending: boolean }
  | { kind: "rename"; field: string; name: string }
  | { kind: "type"; field: string; type: string }
  | { kind: "remove"; field: string; others: boolean }
  | { kind: "fill"; field: string; up: boolean }
  | { kind: "formula"; field: string; expression: string; type?: string; output?: string }
  | { kind: "expand"; field: string; keys: string[]; prefix: boolean }
  | { kind: "explode"; field: string }
  | { kind: "parse_json"; field: string }
  | { kind: "duplicates"; field: string; keep: boolean }
  | { kind: "replace"; field: string }
  | { kind: "split"; field: string }
  | { kind: "group"; field: string }
  | { kind: "unpivot"; field: string }
  | { kind: "filter"; conditions: Condition[] };

export interface Applied {
  workflow: Workflow;
  select: string;
  port: string | null;
}

export const STEP_NAMES = {
  filter: "Filtered rows",
  sort: "Sorted rows",
  rename: "Renamed columns",
  type: "Changed type",
  remove: "Removed columns",
  keep: "Removed other columns",
  fillDown: "Filled down",
  fillUp: "Filled up",
  transform: "Transformed columns",
  copy: "Duplicated column",
  removeDuplicates: "Removed duplicates",
  keepDuplicates: "Kept duplicates",
  replace: "Replaced values",
  split: "Split column",
  group: "Grouped rows",
  unpivot: "Unpivoted other columns",
  parse: "Parsed JSON",
  expand: "Expanded ",
  rowsSuffix: " to rows",
} as const;

export const COPY_SUFFIX = " - Copy";
const CONDITIONS_MODE = "Conditions";
const GROUP_BY = "Group By";
const COUNT = "Count";
const COUNT_FALLBACK = "Rows";
const NESTED = "Replace with the nested value";
const DEFAULT_SEPARATOR = ".";
const DOWN = "Down";
const UP = "Up";
const AND = "And";

export function hasOr(conditions: Condition[]): boolean {
  return conditions.slice(1).some((row) => row.join !== AND);
}

function replaced(workflow: Workflow, node: NodeRecord, config: Row): Workflow {
  return { ...workflow, nodes: workflow.nodes.map((candidate) => (candidate === node ? { ...node, config: { ...node.config, ...config } } : candidate)) };
}

function inserted(workflow: Workflow, node: NodeRecord, port: string, key: string, config: Row, through: string, name: string, prefer: string | null = null): Applied | null {
  const step = insertAfter(workflow, node.id, port, key, config, through, name);
  return step.id === "" ? null : { workflow: step.workflow, select: step.id, port: prefer };
}

function merged(workflow: Workflow, node: NodeRecord, config: Row): Applied {
  return { workflow: replaced(workflow, node, config), select: node.id, port: null };
}

function selectRow(field: string): Row {
  return { field, keep: true, rename: "", type: "" };
}

function outputName(row: Row): string {
  return textOf(row["rename"]).trim() || textOf(row["field"]).trim();
}

function changeRow(row: Row, request: Extract<ColumnRequest, { kind: "rename" | "type" | "remove" }>): Row {
  switch (request.kind) {
    case "rename":
      return { ...row, rename: request.name === row["field"] ? "" : request.name };
    case "type":
      return { ...row, type: request.type };
    case "remove":
      return { ...row, keep: request.others };
  }
}

function selectStep(request: Extract<ColumnRequest, { kind: "rename" | "type" | "remove" }>): string {
  if (request.kind === "rename") {
    return STEP_NAMES.rename;
  }
  if (request.kind === "type") {
    return STEP_NAMES.type;
  }
  return request.others ? STEP_NAMES.keep : STEP_NAMES.remove;
}

function applySelect(workflow: Workflow, node: NodeRecord, port: string, request: Extract<ColumnRequest, { kind: "rename" | "type" | "remove" }>): Applied | null {
  if (node.tool !== "select") {
    const others = request.kind === "remove" && request.others;
    const config = { fields: [changeRow(selectRow(request.field), request)], keep_unlisted: !others };
    return inserted(workflow, node, port, "select", config, "out", selectStep(request));
  }
  const rows = rowsOf(node.config["fields"]);
  const index = rows.findIndex((row) => (row["keep"] ?? true) && outputName(row) === request.field);
  const current = index < 0 ? selectRow(request.field) : (rows[index] as Row);
  const changed = changeRow(current, request);
  let fields = index < 0 ? [...rows, changed] : rows.map((row, position) => (position === index ? changed : row));
  const config: Row = {};
  if (request.kind === "remove" && request.others) {
    fields = fields.map((row) => (row === changed ? row : { ...row, keep: false }));
    config["keep_unlisted"] = false;
  }
  config["fields"] = fields;
  return merged(workflow, node, config);
}

function applyFilter(workflow: Workflow, node: NodeRecord, port: string, tools: ToolIndex, conditions: Condition[]): Applied | null {
  const tool = tools.get(node.tool);
  const mode = tool === undefined ? "" : resolvedConfig(node, tool)["mode"];
  const mergeable = node.tool === "filter" && port === "true" && mode === CONDITIONS_MODE && !hasOr(conditions);
  const rows = conditions.map((row, index) => (index === 0 ? { ...row, join: AND } : row));
  if (mergeable) {
    const existing = rowsOf(node.config["conditions"]).filter((row) => textOf(row["field"]).trim() !== "");
    return merged(workflow, node, { conditions: [...existing, ...rows] });
  }
  return inserted(workflow, node, port, "filter", { mode: CONDITIONS_MODE, conditions: rows }, "true", STEP_NAMES.filter);
}

function applySort(workflow: Workflow, node: NodeRecord, port: string, field: string, descending: boolean): Applied | null {
  const order = descending ? "Descending" : "Ascending";
  if (node.tool === "sort") {
    const fields = rowsOf(node.config["fields"]).filter((row) => row["field"] !== field);
    return merged(workflow, node, { fields: [...fields, { field, order }] });
  }
  return inserted(workflow, node, port, "sort", { fields: [{ field, order }], nulls_last: true }, "out", STEP_NAMES.sort);
}

function applyFill(workflow: Workflow, node: NodeRecord, port: string, tools: ToolIndex, field: string, up: boolean): Applied | null {
  const direction = up ? UP : DOWN;
  const tool = tools.get(node.tool);
  if (node.tool === "fill" && tool !== undefined && resolvedConfig(node, tool)["direction"] === direction) {
    const fields = Array.isArray(node.config["fields"]) ? (node.config["fields"] as string[]) : [];
    return merged(workflow, node, fields.length > 0 && !fields.includes(field) ? { fields: [...fields, field] } : {});
  }
  return inserted(workflow, node, port, "fill", { fields: [field], direction }, "out", up ? STEP_NAMES.fillUp : STEP_NAMES.fillDown);
}

function applyFormula(workflow: Workflow, node: NodeRecord, port: string, request: Extract<ColumnRequest, { kind: "formula" }>): Applied | null {
  const row = { field: request.output || request.field, type: request.type ?? "", expression: request.expression };
  if (node.tool === "formula" && port === "out") {
    const existing = rowsOf(node.config["formulas"]).filter((candidate) => textOf(candidate["field"]).trim() !== "" || textOf(candidate["expression"]).trim() !== "");
    return merged(workflow, node, { formulas: [...existing, row] });
  }
  return inserted(workflow, node, port, "formula", { formulas: [row] }, "out", request.output ? STEP_NAMES.copy : STEP_NAMES.transform);
}

function applyStructure(workflow: Workflow, node: NodeRecord, port: string, request: ColumnRequest): Applied | null {
  switch (request.kind) {
    case "expand": {
      const config = { fields: [request.field], keys: request.keys.join("\n"), prefix: request.prefix, separator: DEFAULT_SEPARATOR };
      return inserted(workflow, node, port, "unnest", config, "out", STEP_NAMES.expand + request.field);
    }
    case "explode":
      return inserted(workflow, node, port, "explode", { fields: [request.field] }, "out", STEP_NAMES.expand + request.field + STEP_NAMES.rowsSuffix);
    case "parse_json":
      return inserted(workflow, node, port, "json_parse", { field: request.field, mode: NESTED }, "out", STEP_NAMES.parse);
    case "duplicates": {
      const through = request.keep ? "duplicates" : "unique";
      const name = request.keep ? STEP_NAMES.keepDuplicates : STEP_NAMES.removeDuplicates;
      return inserted(workflow, node, port, "unique", { fields: [request.field] }, through, name, through);
    }
    case "replace":
      return inserted(workflow, node, port, "find_replace", { fields: [request.field] }, "out", STEP_NAMES.replace);
    case "split":
      return inserted(workflow, node, port, "text_to_columns", { field: request.field, delimiter: "," }, "out", STEP_NAMES.split);
    case "group": {
      const count = request.field !== COUNT ? COUNT : COUNT_FALLBACK;
      const fields = [
        { field: request.field, action: GROUP_BY, name: "" },
        { field: request.field, action: COUNT, name: count },
      ];
      return inserted(workflow, node, port, "summarize", { fields }, "out", STEP_NAMES.group);
    }
    case "unpivot":
      return inserted(workflow, node, port, "transpose", { keys: [request.field] }, "out", STEP_NAMES.unpivot);
    default:
      return null;
  }
}

export function applyColumnRequest(workflow: Workflow, tools: ToolIndex, nodeId: string, port: string, request: ColumnRequest): Applied | null {
  const node = nodeById(workflow, nodeId);
  if (node === undefined) {
    return null;
  }
  switch (request.kind) {
    case "filter":
      return applyFilter(workflow, node, port, tools, request.conditions);
    case "sort":
      return applySort(workflow, node, port, request.field, request.descending);
    case "rename":
    case "type":
    case "remove":
      return applySelect(workflow, node, port, request);
    case "fill":
      return applyFill(workflow, node, port, tools, request.field, request.up);
    case "formula":
      return applyFormula(workflow, node, port, request);
    default:
      return applyStructure(workflow, node, port, request);
  }
}
