/// docs/web/controller.md
import { Bridge, checkProtocol, problemOf } from "./bridge";
import { PAGE_ROWS } from "./format";
import { applyColumnRequest, type ColumnRequest } from "./column-actions";
import { CARD_HEIGHT, CARD_WIDTH, DUPLICATE_OFFSET, revealView, snap, type Point, type Size, type View } from "./geometry";
import { updateNode, type NodeChange } from "./node-config";
import { HISTORY_DELAY, record, sameWorkflow, startHistory, stepBack, stepForward, type History } from "./history";
import type { ConnectionRecord, Frame, Fragment, Problem, Preferences, Reply, Workflow } from "./protocol";
import {
  CONSOLE_LIMIT,
  DEFAULT_LAYOUT,
  idleData,
  isDirty,
  LAYOUT_LIMITS,
  Store,
  type BottomTab,
  type ConsoleFilter,
  type Layout,
  type NoticeTone,
  type Panel,
  type ThemeName,
} from "./store";
import {
  addNode,
  connect,
  disconnect,
  freeSpot,
  indexTools,
  leftTop,
  moveNodes,
  removeNodes,
  sameConnection,
  type Failure,
} from "./workflow";

const PREVIEW_DELAY = 350;
const SAVE_DELAY = 400;
const REFUSED: Readonly<Record<Failure, string>> = {
  cycle: "Connections form a loop.",
  invalid_connection: "Those ports cannot be connected.",
};
const BAD_CLIPBOARD = "The clipboard does not hold workflow tools.";
const PASTE_ATTEMPTS = 3;

function firstProblem(reply: { problems: Problem[] }): Problem {
  return reply.problems[0] ?? problemOf("unknown", "Something went wrong.");
}

function clamp(value: number, [low, high]: readonly [number, number]): number {
  return Math.min(high, Math.max(low, value));
}

export class Controller {
  private bridge: Bridge | null = null;
  private previewSeq = 0;
  private noticeId = 0;
  private previewTimer: number | undefined;
  private saveTimer: number | undefined;
  private historyTimer: number | undefined;
  private preferPort: string | null = null;
  private pointer: Point | null = null;
  private reported = "";

  constructor(readonly store: Store) {
    store.subscribe(() => this.reportDocument());
  }

  async start(): Promise<void> {
    try {
      const bridge = await Bridge.connect();
      this.bridge = bridge;
      const hello = await bridge.hello();
      if (!hello.ok) {
        return this.fail(firstProblem(hello));
      }
      const mismatch = checkProtocol(hello);
      if (mismatch !== null) {
        return this.fail(mismatch);
      }
      const [registry, preferences] = await Promise.all([bridge.registry(), bridge.loadPreferences()]);
      if (!registry.ok) {
        return this.fail(firstProblem(registry));
      }
      this.store.set({
        hello,
        registry,
        tools: indexTools(registry),
        phase: "ready",
        ...(preferences.ok ? this.restored(preferences) : {}),
      });
      bridge.onCloseRequested(() => void this.closeWindow());
      bridge.onLog((record) => this.store.set({ console: [...this.store.getState().console, record].slice(-CONSOLE_LIMIT) }));
      const history = await bridge.logHistory();
      if (history.ok) {
        const seen = new Set(this.store.getState().console.map((record) => record.at + record.event));
        const earlier = history.records.filter((record) => !seen.has(record.at + record.event));
        this.store.set({ console: [...earlier, ...this.store.getState().console].slice(-CONSOLE_LIMIT) });
      }
      if (hello.startup_path !== null) {
        await this.openDocument(hello.startup_path, true);
      }
    } catch (error) {
      this.fail(error instanceof Error ? problemOf("unexpected", error.message) : (error as Problem));
    }
  }

  private fail(problem: Problem): void {
    this.store.set({ phase: "failed", failure: problem });
  }

  private restored(preferences: Preferences): { theme: ThemeName; layout: Layout } {
    const saved = (preferences.layout ?? {}) as Partial<Layout>;
    const current = this.store.getState().layout;
    return {
      theme: preferences.theme,
      layout: {
        side: clamp(saved.side ?? current.side, LAYOUT_LIMITS.side),
        properties: clamp(saved.properties ?? current.properties, LAYOUT_LIMITS.properties),
        bottom: clamp(saved.bottom ?? current.bottom, LAYOUT_LIMITS.bottom),
        show: { ...current.show, ...saved.show },
      },
    };
  }

  private need(): Bridge {
    if (this.bridge === null) {
      throw problemOf("no_host", "The host is not connected.");
    }
    return this.bridge;
  }

  private reportDocument(): void {
    const { doc, phase } = this.store.getState();
    if (phase !== "ready" || this.bridge === null) {
      return;
    }
    const state = { name: doc.name, path: doc.path, dirty: isDirty(doc) };
    const key = JSON.stringify(state);
    if (key !== this.reported) {
      this.reported = key;
      void this.bridge.setDocumentState(state);
    }
  }

  notify(tone: NoticeTone, text: string): void {
    this.noticeId += 1;
    this.store.set({ notice: { id: this.noticeId, tone, text } });
  }

  private report(problem: Problem): void {
    this.notify(problem.level === "error" ? "danger" : "info", problem.text);
  }

  setTheme(theme: ThemeName): void {
    this.store.set({ theme });
    void this.bridge?.savePreferences({ theme });
  }

  setLayout(change: Partial<Layout>): void {
    const current = this.store.getState().layout;
    const layout: Layout = {
      side: clamp(change.side ?? current.side, LAYOUT_LIMITS.side),
      properties: clamp(change.properties ?? current.properties, LAYOUT_LIMITS.properties),
      bottom: clamp(change.bottom ?? current.bottom, LAYOUT_LIMITS.bottom),
      show: change.show ?? current.show,
    };
    this.store.set({ layout });
    window.clearTimeout(this.saveTimer);
    this.saveTimer = window.setTimeout(() => void this.bridge?.savePreferences({ layout }), SAVE_DELAY);
  }

  togglePanel(panel: Panel): void {
    const { show } = this.store.getState().layout;
    this.setLayout({ show: { ...show, [panel]: !show[panel] } });
  }

  resetLayout(): void {
    this.setLayout(DEFAULT_LAYOUT);
  }

  setBottomTab(bottomTab: BottomTab): void {
    this.store.set({ bottomTab });
  }

  setConsoleFilter(consoleFilter: ConsoleFilter): void {
    this.store.set({ consoleFilter });
  }

  clearConsole(): void {
    this.store.set({ console: [] });
  }

  setView(view: View): void {
    this.store.set({ view });
  }

  requestFit(): void {
    this.store.set({ fit: this.store.getState().fit + 1 });
  }

  setCanvasSize(canvas: Size): void {
    this.store.set({ canvas });
  }

  private async load(workflow: Workflow, path: string | null, name: string): Promise<void> {
    window.clearTimeout(this.previewTimer);
    this.previewSeq += 1;
    window.clearTimeout(this.historyTimer);
    this.store.set({
      doc: { workflow, saved: workflow, path, name },
      selection: new Set(),
      wire: null,
      history: startHistory(workflow),
      pending: false,
      data: idleData(),
      run: { running: false, result: null },
      messages: [],
    });
    this.requestFit();
    await this.bridge?.clearCache();
  }

  async confirmDiscard(): Promise<boolean> {
    const { doc } = this.store.getState();
    if (!isDirty(doc)) {
      return true;
    }
    const answer = await this.need().askSaveChanges(doc.name);
    if (!answer.ok) {
      this.report(firstProblem(answer));
      return false;
    }
    if (answer.choice === "save") {
      return this.saveDocument();
    }
    return answer.choice === "discard";
  }

  async newDocument(): Promise<void> {
    if (!(await this.confirmDiscard())) {
      return;
    }
    const reply = await this.need().newWorkflow();
    if (reply.ok) {
      await this.load(reply.workflow, null, reply.name);
    } else {
      this.report(firstProblem(reply));
    }
  }

  async openDocument(path?: string, force = false): Promise<void> {
    if (!force && !(await this.confirmDiscard())) {
      return;
    }
    const current = this.store.getState().doc.path;
    const reply = await this.need().openWorkflow(path === undefined ? { current } : { path });
    if (!reply.ok) {
      this.report(firstProblem(reply));
    } else if (!reply.cancelled && reply.workflow !== undefined) {
      await this.load(reply.workflow, reply.path ?? null, reply.name ?? "Untitled");
    }
  }

  private async persist(save: (workflow: Workflow, path: string | null) => Promise<Reply<{ cancelled: boolean; path?: string; name?: string }>>): Promise<boolean> {
    this.flushHistory();
    const { doc } = this.store.getState();
    const reply = await save(doc.workflow, doc.path);
    if (!reply.ok) {
      this.report(firstProblem(reply));
      return false;
    }
    if (reply.cancelled) {
      return false;
    }
    const current = this.store.getState().doc;
    this.store.set({
      doc: { ...current, saved: doc.workflow, path: reply.path ?? current.path, name: reply.name ?? current.name },
    });
    this.notify("success", "Saved " + (reply.name ?? doc.name));
    return true;
  }

  saveDocument(): Promise<boolean> {
    const bridge = this.need();
    return this.persist((workflow, path) => bridge.saveWorkflow({ workflow, path }));
  }

  async exportFabric(): Promise<void> {
    this.flushHistory();
    const { doc } = this.store.getState();
    const reply = await this.need().exportFabric({ workflow: doc.workflow, path: doc.path });
    if (!reply.ok) {
      const problem = firstProblem(reply);
      const node = doc.workflow.nodes.find((item) => item.id === problem.node);
      const name = node === undefined ? "" : (node.note || (this.store.getState().tools.get(node.tool)?.label ?? node.tool)) + ": ";
      this.notify("danger", "Export to Fabric failed. " + name + problem.text);
    } else if (!reply.cancelled) {
      this.notify("success", "Exported " + (reply.path ?? doc.name));
    }
  }

  saveDocumentAs(): Promise<boolean> {
    const bridge = this.need();
    return this.persist((workflow, path) => bridge.saveWorkflowAs({ workflow, path }));
  }

  async closeWindow(): Promise<void> {
    if (await this.confirmDiscard()) {
      await this.need().closeWindow();
    }
  }

  select(ids: Iterable<string>): void {
    const selection = new Set(ids);
    this.store.set({ selection, wire: null });
    this.refreshPreview(true);
  }

  selectWire(wire: ConnectionRecord | null): void {
    this.store.set({ selection: new Set(), wire });
    this.refreshPreview(true);
  }

  selectAll(): void {
    this.select(this.store.getState().doc.workflow.nodes.map((node) => node.id));
  }

  reveal(id: string): void {
    const { doc, view, canvas } = this.store.getState();
    const node = doc.workflow.nodes.find((candidate) => candidate.id === id);
    if (node !== undefined) {
      this.select([id]);
      this.store.set({ view: revealView(view, canvas, node) });
    }
  }

  setPointer(point: Point | null): void {
    this.pointer = point;
  }

  commit(workflow: Workflow, content: boolean): void {
    const state = this.store.getState();
    if (workflow === state.doc.workflow) {
      return;
    }
    this.store.set({
      doc: { ...state.doc, workflow },
      pending: true,
      ...(content ? { run: { running: false, result: null } } : {}),
    });
    window.clearTimeout(this.historyTimer);
    this.historyTimer = window.setTimeout(() => this.flushHistory(), HISTORY_DELAY);
    if (content) {
      this.refreshPreview(false);
    }
  }

  flushHistory(): void {
    window.clearTimeout(this.historyTimer);
    const { doc, history, pending } = this.store.getState();
    if (!pending) {
      return;
    }
    const workflow = sameWorkflow(doc.saved, doc.workflow) ? doc.saved : doc.workflow;
    this.store.set({ doc: { ...doc, workflow }, history: record(history, workflow), pending: false });
  }

  private restore(history: History): void {
    const { doc, selection, wire } = this.store.getState();
    const workflow = history.current;
    const known = new Set(workflow.nodes.map((node) => node.id));
    const kept = new Set([...selection].filter((id) => known.has(id)));
    this.store.set({
      history,
      pending: false,
      doc: { ...doc, workflow },
      selection: kept,
      wire: wire !== null && workflow.connections.some((candidate) => sameConnection(candidate, wire)) ? wire : null,
      run: { running: false, result: null },
    });
    this.refreshPreview(true);
  }

  undo(): void {
    this.flushHistory();
    const history = stepBack(this.store.getState().history);
    if (history !== null) {
      this.restore(history);
    }
  }

  redo(): void {
    this.flushHistory();
    const history = stepForward(this.store.getState().history);
    if (history !== null) {
      this.restore(history);
    }
  }

  moveSelected(dx: number, dy: number, ids: ReadonlySet<string>): void {
    const { doc } = this.store.getState();
    this.commit(moveNodes(doc.workflow, ids, dx, dy), false);
  }

  addTool(key: string, x: number, y: number): void {
    const { doc, tools } = this.store.getState();
    const tool = tools.get(key);
    if (tool === undefined) {
      return;
    }
    const added = addNode(doc.workflow, tool, x, y);
    this.store.set({ selection: new Set([added.id]), wire: null });
    this.commit(added.workflow, true);
    this.refreshPreview(true);
  }

  addToolAtCenter(key: string): void {
    const { view, canvas, doc } = this.store.getState();
    const x = snap((canvas.width / 2 - view.x) / view.k - CARD_WIDTH / 2);
    const y = snap((canvas.height / 2 - view.y) / view.k - CARD_HEIGHT / 2);
    const spot = freeSpot(doc.workflow, x, y);
    this.addTool(key, spot.x, spot.y);
  }

  connectPorts(connection: ConnectionRecord, replacing: ConnectionRecord | null): boolean {
    const { doc, tools } = this.store.getState();
    const target = doc.workflow.nodes.find((node) => node.id === connection.to);
    const port = target === undefined ? undefined : tools.get(target.tool)?.inputs.find((candidate) => candidate.name === connection.to_port);
    if (port === undefined) {
      this.notify("danger", REFUSED.invalid_connection);
      return false;
    }
    const base = replacing === null ? doc.workflow : disconnect(doc.workflow, replacing);
    const outcome = connect(base, connection, !port.multiple);
    if (!outcome.ok) {
      this.notify("danger", REFUSED[outcome.failure]);
      return false;
    }
    this.store.set({ selection: new Set(), wire: connection });
    this.commit(outcome.workflow, true);
    this.refreshPreview(true);
    return true;
  }

  deleteSelection(): void {
    const { doc, selection, wire } = this.store.getState();
    const workflow = selection.size > 0 ? removeNodes(doc.workflow, selection) : wire !== null ? disconnect(doc.workflow, wire) : doc.workflow;
    if (workflow === doc.workflow) {
      return;
    }
    this.store.set({ selection: new Set(), wire: null });
    this.commit(workflow, true);
    this.refreshPreview(true);
  }

  async copySelection(): Promise<boolean> {
    const { doc, selection } = this.store.getState();
    if (selection.size === 0) {
      return false;
    }
    const bridge = this.need();
    const extracted = await bridge.fragmentExtract(doc.workflow, [...selection]);
    if (!extracted.ok) {
      this.report(firstProblem(extracted));
      return false;
    }
    const written = await bridge.clipboardWrite(extracted.fragment);
    if (!written.ok) {
      this.report(firstProblem(written));
    }
    return written.ok;
  }

  async cutSelection(): Promise<void> {
    if (await this.copySelection()) {
      this.deleteSelection();
    }
  }

  private async place(fragment: Fragment, delta: (fragment: Fragment) => Point): Promise<void> {
    const bridge = this.need();
    for (let attempt = 0; attempt < PASTE_ATTEMPTS; attempt += 1) {
      const base = this.store.getState().doc.workflow;
      const { x, y } = delta(fragment);
      const inserted = await bridge.fragmentInsert(base, fragment, x, y);
      if (!inserted.ok) {
        this.report(firstProblem(inserted));
        return;
      }
      if (this.store.getState().doc.workflow === base) {
        this.store.set({ selection: new Set(inserted.ids), wire: null });
        this.commit(inserted.workflow, true);
        this.refreshPreview(true);
        return;
      }
    }
  }

  async paste(at?: Point): Promise<void> {
    const reply = await this.need().clipboardRead();
    if (!reply.ok) {
      this.notify("info", BAD_CLIPBOARD);
      return;
    }
    const { view, canvas } = this.store.getState();
    const target = at ?? this.pointer ?? { x: (canvas.width / 2 - view.x) / view.k, y: (canvas.height / 2 - view.y) / view.k };
    await this.place(reply.fragment, (fragment) => {
      if (fragment.nodes.length === 0) {
        return { x: 0, y: 0 };
      }
      const corner = leftTop(fragment.nodes);
      return { x: Math.round(target.x - corner.x), y: Math.round(target.y - corner.y) };
    });
  }

  async duplicateSelection(): Promise<void> {
    const { doc, selection } = this.store.getState();
    if (selection.size === 0) {
      return;
    }
    const extracted = await this.need().fragmentExtract(doc.workflow, [...selection]);
    if (!extracted.ok) {
      this.report(firstProblem(extracted));
      return;
    }
    await this.place(extracted.fragment, () => ({ x: DUPLICATE_OFFSET, y: DUPLICATE_OFFSET }));
  }

  requestRename(): void {
    const state = this.store.getState();
    if (state.selection.size !== 1) {
      return;
    }
    if (!state.layout.show.properties) {
      this.togglePanel("properties");
    }
    this.store.set({ rename: state.rename + 1 });
  }

  runSelected(): void {
    const { selection } = this.store.getState();
    const only = selection.size === 1 ? [...selection][0] : undefined;
    if (only !== undefined) {
      void this.run(only);
    }
  }

  refreshPreview(immediate: boolean): void {
    window.clearTimeout(this.previewTimer);
    const { selection } = this.store.getState();
    const only = selection.size === 1 ? [...selection][0] ?? null : null;
    this.previewSeq += 1;
    if (only === null) {
      this.store.set({ data: idleData() });
      return;
    }
    const seq = this.previewSeq;
    const { data, run } = this.store.getState();
    const produced = run.result === null ? [] : Object.keys(run.result.nodes[only]?.ports ?? {});
    this.store.set({ data: { ...idleData(), node: only, status: "loading", port: data.node === only ? data.port : null } });
    this.previewTimer = window.setTimeout(
      () => void (produced.length > 0 ? this.loadFull(only, produced, seq) : this.loadPreview(only, seq)),
      immediate ? 0 : PREVIEW_DELAY,
    );
  }

  private pickPort(ports: string[]): string | null {
    const wanted = this.store.getState().data.port ?? this.preferPort;
    this.preferPort = null;
    return wanted !== null && ports.includes(wanted) ? wanted : (ports[0] ?? null);
  }

  private async loadFull(node: string, ports: string[], seq: number): Promise<void> {
    const bridge = this.need();
    const replies = await Promise.all(ports.map((port) => bridge.resultRows({ node, port, offset: 0, limit: PAGE_ROWS })));
    if (seq !== this.previewSeq) {
      return;
    }
    const frames: Record<string, Frame> = {};
    replies.forEach((reply, index) => {
      const port = ports[index];
      if (reply.ok && port !== undefined) {
        frames[port] = reply.frame;
      }
    });
    const found = Object.keys(frames);
    if (found.length === 0) {
      await this.loadPreview(node, seq);
      return;
    }
    this.store.set({ data: { node, status: "ready", full: true, frames, port: this.pickPort(found), limit: PAGE_ROWS, problem: null } });
  }

  private async loadPreview(node: string, seq: number): Promise<void> {
    const { doc } = this.store.getState();
    const outcome = await this.need().preview({ workflow: doc.workflow, path: doc.path, node });
    if (seq !== this.previewSeq) {
      return;
    }
    if (!outcome.ok) {
      this.store.set({ data: { ...idleData(), node, status: "failed", problem: firstProblem(outcome) } });
      return;
    }
    const ports = Object.keys(outcome.frames);
    this.store.set({
      data: {
        node,
        status: ports.length > 0 ? "ready" : "failed",
        full: false,
        frames: outcome.frames as Record<string, Frame>,
        port: this.pickPort(ports),
        limit: outcome.limit,
        problem: outcome.problem,
      },
    });
  }

  setPort(port: string): void {
    const { data } = this.store.getState();
    this.store.set({ data: { ...data, port } });
  }

  host(): Bridge {
    return this.need();
  }

  editNode(id: string, change: NodeChange): void {
    const { doc } = this.store.getState();
    this.commit(updateNode(doc.workflow, id, change), change.config !== undefined);
  }

  applyColumn(nodeId: string, port: string, request: ColumnRequest): void {
    const { doc, tools } = this.store.getState();
    const applied = applyColumnRequest(doc.workflow, tools, nodeId, port, request);
    if (applied === null) {
      return;
    }
    this.preferPort = applied.port;
    this.store.set({ selection: new Set([applied.select]), wire: null });
    this.commit(applied.workflow, true);
    this.refreshPreview(true);
  }

  async run(scope: string | null): Promise<void> {
    const state = this.store.getState();
    if (state.run.running) {
      return;
    }
    this.store.set({ run: { ...state.run, running: true } });
    const outcome = await this.need().run({ workflow: state.doc.workflow, path: state.doc.path, scope });
    if (!outcome.ok) {
      this.store.set({ run: { running: false, result: null }, messages: outcome.problems, bottomTab: "messages" });
      this.report(firstProblem(outcome));
      return;
    }
    const failed = !outcome.success;
    this.store.set({
      run: { running: false, result: outcome },
      messages: outcome.messages,
      bottomTab: failed ? "messages" : this.store.getState().bottomTab,
    });
    const summary = outcome.messages[outcome.messages.length - 1];
    this.notify(failed ? "danger" : "success", failed ? "The run had errors." : (summary?.text ?? "Run complete."));
    this.refreshPreview(true);
  }

  async clearCache(): Promise<void> {
    const reply = await this.need().clearCache();
    if (reply.ok) {
      this.store.set({ run: { running: false, result: null } });
      this.notify("info", "Cleared the result cache.");
    }
  }
}
