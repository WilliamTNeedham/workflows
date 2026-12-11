/// docs/web/bridge.md
import {
  PROTOCOL,
  type Condition,
  type DistinctResult,
  type Exported,
  type ExpressionCheck,
  type Failure,
  type Fragment,
  type Frame,
  type Hello,
  type JobFailure,
  type JobOutcome,
  type JobResult,
  type LogHistory,
  type LogRecord,
  type Opened,
  type Picked,
  type PreviewRequest,
  type PreviewResult,
  type Preferences,
  type Problem,
  type Registry,
  type Reply,
  type RunRequest,
  type RunResult,
  type ToolStateResult,
  type SaveChoice,
  type Saved,
  type SchemasResult,
  type Started,
  type Workflow,
} from "./protocol";

type Slot = (text?: string) => Promise<string>;

interface HostSignal {
  connect(listener: (text: string) => void): void;
}

interface HostObject {
  [slot: string]: Slot | HostSignal;
}

interface Channel {
  objects: Record<string, HostObject>;
}

declare global {
  interface Window {
    QWebChannel?: new (transport: unknown, ready: (channel: Channel) => void) => unknown;
    qt?: { webChannelTransport?: unknown };
  }
}

const OBJECT = "workflow";

export function problemOf(code: string, text: string): Problem {
  return { level: "error", code, node: null, detail: {}, text };
}

export function failureOf(code: string, text: string): Failure {
  return { ok: false, problems: [problemOf(code, text)] };
}

type Settled<T extends JobResult> = T | JobFailure;
type Listener = () => void;
type LogListener = (record: LogRecord) => void;

export class Bridge {
  private readonly waiting = new Map<number, (outcome: JobOutcome) => void>();
  private readonly early = new Map<number, JobOutcome>();
  private readonly closers = new Set<Listener>();
  private readonly loggers = new Set<LogListener>();

  constructor(private readonly host: HostObject) {
    (host["job_finished"] as HostSignal).connect((text) => this.finished(JSON.parse(text) as JobOutcome));
    (host["close_requested"] as HostSignal).connect(() => this.closers.forEach((listener) => listener()));
    (host["log_record"] as HostSignal).connect((text) => {
      const record = JSON.parse(text) as LogRecord;
      this.loggers.forEach((listener) => listener(record));
    });
  }

  static connect(): Promise<Bridge> {
    return new Promise((resolve, reject) => {
      const transport = window.qt?.webChannelTransport;
      if (window.QWebChannel === undefined || transport === undefined) {
        reject(problemOf("no_host", "This page must be opened by Workflow (workflow web), not in a plain browser."));
        return;
      }
      new window.QWebChannel(transport, (channel) => {
        const host = channel.objects[OBJECT];
        if (host === undefined) {
          reject(problemOf("no_host", "The Workflow host object is missing."));
          return;
        }
        resolve(new Bridge(host));
      });
    });
  }

  private async call<T>(name: string, request?: object): Promise<Reply<T>> {
    const slot = this.host[name] as Slot;
    const text = await (request === undefined ? slot() : slot(JSON.stringify(request)));
    return JSON.parse(text) as Reply<T>;
  }

  private finished(outcome: JobOutcome): void {
    const listener = this.waiting.get(outcome.ticket);
    if (listener === undefined) {
      this.early.set(outcome.ticket, outcome);
      return;
    }
    this.waiting.delete(outcome.ticket);
    listener(outcome);
  }

  private async job<T extends JobResult>(name: string, kind: T["kind"], request: object): Promise<Settled<T>> {
    const started = await this.call<Started>(name, request);
    if (!started.ok) {
      return { ok: false, kind, ticket: 0, problems: started.problems };
    }
    const ready = this.early.get(started.ticket);
    if (ready !== undefined) {
      this.early.delete(started.ticket);
      return ready as Settled<T>;
    }
    return new Promise((resolve) => {
      this.waiting.set(started.ticket, (outcome) => resolve(outcome as Settled<T>));
    });
  }

  onCloseRequested(listener: Listener): () => void {
    this.closers.add(listener);
    return () => this.closers.delete(listener);
  }

  onLog(listener: LogListener): () => void {
    this.loggers.add(listener);
    return () => this.loggers.delete(listener);
  }

  logHistory(): Promise<Reply<LogHistory>> {
    return this.call("log_history");
  }

  hello(): Promise<Reply<Hello>> {
    return this.call("hello");
  }

  registry(): Promise<Reply<Registry>> {
    return this.call("registry");
  }

  loadPreferences(): Promise<Reply<Preferences>> {
    return this.call("load_preferences");
  }

  savePreferences(preferences: Partial<Preferences>): Promise<Reply<object>> {
    return this.call("save_preferences", preferences);
  }

  newWorkflow(): Promise<Reply<{ path: null; name: string; workflow: Workflow }>> {
    return this.call("new_workflow");
  }

  openWorkflow(request: { path?: string; current?: string | null }): Promise<Reply<Opened>> {
    return this.call("open_workflow", request);
  }

  saveWorkflow(request: { workflow: Workflow; path: string | null }): Promise<Reply<Saved>> {
    return this.call("save_workflow", request);
  }

  saveWorkflowAs(request: { workflow: Workflow; path: string | null }): Promise<Reply<Saved>> {
    return this.call("save_workflow_as", request);
  }

  exportFabric(request: { workflow: Workflow; path: string | null }): Promise<Reply<Exported>> {
    return this.call("export_fabric", request);
  }

  askSaveChanges(name: string): Promise<Reply<{ choice: SaveChoice }>> {
    return this.call("ask_save_changes", { name });
  }

  setDocumentState(state: { name: string; path: string | null; dirty: boolean }): Promise<Reply<object>> {
    return this.call("set_document_state", state);
  }

  closeWindow(): Promise<Reply<object>> {
    return this.call("close_window");
  }

  pickFile(request: {
    kind: "open" | "save";
    title?: string;
    filter?: string;
    current?: string;
    path: string | null;
  }): Promise<Reply<Picked>> {
    return this.call("pick_file", request);
  }

  validateExpression(request: {
    expression: string;
    columns?: string[] | null;
    row_references?: boolean;
  }): Promise<Reply<ExpressionCheck>> {
    return this.call("validate_expression", request);
  }

  validateConditions(request: { conditions: Condition[]; field: string; type: string }): Promise<Reply<{ valid: boolean; problem: Problem | null }>> {
    return this.call("validate_conditions", request);
  }

  fragmentExtract(workflow: Workflow, ids: string[]): Promise<Reply<{ fragment: Fragment }>> {
    return this.call("fragment_extract", { workflow, ids });
  }

  fragmentInsert(
    workflow: Workflow,
    fragment: Fragment,
    dx: number,
    dy: number,
  ): Promise<Reply<{ workflow: Workflow; ids: string[] }>> {
    return this.call("fragment_insert", { workflow, fragment, dx, dy });
  }

  clipboardWrite(fragment: Fragment): Promise<Reply<object>> {
    return this.call("clipboard_write", { fragment });
  }

  clipboardRead(): Promise<Reply<{ fragment: Fragment }>> {
    return this.call("clipboard_read");
  }

  preview(request: PreviewRequest): Promise<Settled<PreviewResult>> {
    return this.job("start_preview", "preview", request);
  }

  inputSchemas(request: Omit<PreviewRequest, "limit">): Promise<Settled<SchemasResult>> {
    return this.job("start_input_schemas", "input_schemas", request);
  }

  distinctValues(
    request: Omit<PreviewRequest, "limit"> & { port: string; column: string; limit?: number },
  ): Promise<Settled<DistinctResult>> {
    return this.job("start_distinct_values", "distinct_values", request);
  }

  toolState(request: { tool: string; config: Record<string, unknown>; path: string | null }): Promise<Settled<ToolStateResult>> {
    return this.job("start_tool_state", "tool_state", request);
  }

  run(request: RunRequest): Promise<Settled<RunResult>> {
    return this.job("start_run", "run", request);
  }

  resultRows(request: {
    node: string;
    port: string;
    offset?: number;
    limit?: number;
  }): Promise<Reply<{ node: string; port: string; frame: Frame }>> {
    return this.call("result_rows", request);
  }

  clearCache(): Promise<Reply<{ cache_entries: number }>> {
    return this.call("clear_cache");
  }
}

export function checkProtocol(hello: Hello): Problem | null {
  if (hello.protocol === PROTOCOL) {
    return null;
  }
  return problemOf(
    "protocol_mismatch",
    "The host speaks protocol " + hello.protocol + " but this page speaks " + PROTOCOL + "; rebuild the web designer.",
  );
}
