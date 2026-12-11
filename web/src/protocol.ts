/// docs/web/protocol.md
export const PROTOCOL = 3;

export type Level = "info" | "warning" | "error";

export interface Problem {
  level: Level;
  code: string;
  node: string | null;
  detail: Record<string, unknown>;
  text: string;
}

export interface Failure {
  ok: false;
  problems: Problem[];
}

export type Reply<T> = ({ ok: true } & T) | Failure;

export type SettingKind =
  | "text"
  | "multiline"
  | "integer"
  | "number"
  | "boolean"
  | "choice"
  | "file_open"
  | "file_save"
  | "column"
  | "columns"
  | "expression"
  | "table"
  | "conditions";

export interface Port {
  name: string;
  label: string;
  multiple: boolean;
  optional: boolean;
  mark: string;
}

export interface Setting {
  key: string;
  label: string;
  kind: SettingKind;
  default: unknown;
  initial: unknown;
  choices: string[];
  labels: Record<string, string> | null;
  port: string;
  columns: Setting[];
  file_filter: string;
  minimum: number | null;
  visible_when: [string, string | string[]] | null;
  also_when: [string, string | string[]] | null;
  extra_fields: string[];
  row_references: boolean;
  suggest: boolean;
  secret: boolean;
}

export interface Tool {
  key: string;
  label: string;
  category: string;
  summary: string;
  icon: string;
  svg: string;
  inputs: Port[];
  outputs: Port[];
  sink_port: string | null;
  dynamic: boolean;
  settings: Setting[];
}

export interface FormulaFunction {
  name: string;
  category: string;
  minimum: number;
  maximum: number | null;
}

export interface TypeCatalog {
  common: string[];
  more: string[];
  choices: string[];
  labels: Record<string, string>;
  kinds: Record<string, TypeKind>;
}

export type Family = "text" | "number" | "date" | "true/false" | "other";
export type Arity = "none" | "one" | "two" | "list";

export interface Operator {
  key: string;
  label: string;
  date_label: string;
  families: Family[];
  arity: Arity;
  value_family: Family | null;
  negative: boolean;
}

export interface Condition {
  join: string;
  field: string;
  operator: string;
  value: string;
  value2: string;
  values: Array<string | null>;
}

export interface ConditionCatalog {
  joins: string[];
  operators: Operator[];
  defaults: Record<Family, string>;
  blank: Condition;
}

export interface Registry {
  categories: string[];
  tools: Tool[];
  types: TypeCatalog;
  conditions: ConditionCatalog;
  type_icons: Record<string, string>;
  functions: FormulaFunction[];
}

export type LogLevel = "debug" | "info" | "warning" | "error" | "critical";

export interface LogFailure {
  kind: string;
  text: string;
  trace: string[];
}

export interface LogRecord {
  at: string;
  level: LogLevel;
  event: string;
  text: string;
  run: string;
  workflow: string;
  node: string;
  step: string;
  tool: string;
  rows: number | null;
  seconds: number | null;
  detail: Record<string, unknown>;
  failure: LogFailure | null;
}

export interface LogHistory {
  records: LogRecord[];
}

export interface Hello {
  protocol: number;
  app: string;
  version: string;
  startup_path: string | null;
  dev: boolean;
  platform: string;
}

export interface NodeRecord {
  id: string;
  tool: string;
  x: number;
  y: number;
  note: string;
  config: Record<string, unknown>;
}

export interface ConnectionRecord {
  from: string;
  from_port: string;
  to: string;
  to_port: string;
}

export interface Workflow {
  format: "workflow.workflow";
  version: number;
  name: string;
  nodes: NodeRecord[];
  connections: ConnectionRecord[];
}

export interface Fragment {
  format: "workflow.fragment";
  version: number;
  nodes: NodeRecord[];
  connections: ConnectionRecord[];
}

export interface Preferences {
  theme: "light" | "dark";
  layout: unknown;
}

export interface Opened {
  cancelled: boolean;
  path?: string;
  name?: string;
  workflow?: Workflow;
}

export interface Saved {
  cancelled: boolean;
  path?: string;
  name?: string;
}

export interface Exported {
  cancelled: boolean;
  path?: string;
}

export type SaveChoice = "save" | "discard" | "cancel";

export interface Picked {
  cancelled: boolean;
  path?: string;
}

export interface ExpressionCheck {
  valid: boolean;
  empty: boolean;
  problem: Problem | null;
}

export type TypeKind =
  | "text"
  | "category"
  | "record"
  | "list"
  | "integer"
  | "fixed"
  | "decimal"
  | "date"
  | "datetime"
  | "time"
  | "duration"
  | "bool"
  | "other";

export type NestedKind = "record" | "list" | "json";

export interface Column {
  name: string;
  dtype: string;
  kind: TypeKind;
  nested: NestedKind | null;
  numeric: boolean;
  family: Family;
  type: string;
  group: string;
  text_tools: boolean;
  keys: string[];
}

export type Cell = null | string | number | boolean | Cell[] | { [key: string]: Cell };

export interface Frame {
  columns: Column[];
  rows: Cell[][];
  height: number;
  offset: number;
}

export interface SchemaColumn {
  name: string;
  dtype: string;
  kind: TypeKind;
  family: Family;
}

export interface Started {
  ticket: number;
}

export interface PreviewResult {
  ok: true;
  kind: "preview";
  ticket: number;
  node: string;
  limit: number;
  full: boolean;
  frames: Record<string, Frame>;
  problem: Problem | null;
  messages: Problem[];
}

export interface SchemasResult {
  ok: true;
  kind: "input_schemas";
  ticket: number;
  node: string;
  schemas: Record<string, SchemaColumn[][]>;
}

export interface DistinctResult {
  ok: true;
  kind: "distinct_values";
  ticket: number;
  node: string;
  port: string;
  column: string;
  values: Cell[];
  truncated: boolean;
}

export interface NodeRun {
  ports: Record<string, { rows: number; columns: number }>;
  reused: boolean;
  failed: boolean;
}

export interface RunResult {
  ok: true;
  kind: "run";
  ticket: number;
  scope: string | null;
  success: boolean;
  seconds: number;
  nodes: Record<string, NodeRun>;
  messages: Problem[];
  cache_entries: number;
}

export interface ToolStateResult {
  ok: true;
  kind: "tool_state";
  ticket: number;
  tool: string;
  values: Record<string, unknown>;
  choices: Record<string, string[]>;
}

export type JobResult = PreviewResult | SchemasResult | DistinctResult | RunResult | ToolStateResult;

export interface JobFailure {
  ok: false;
  kind: JobResult["kind"];
  ticket: number;
  problems: Problem[];
}

export type JobOutcome = JobResult | JobFailure;

export interface PreviewRequest {
  workflow: Workflow;
  path: string | null;
  node: string;
  limit?: number;
}

export interface RunRequest {
  workflow: Workflow;
  path: string | null;
  scope: string | null;
}
