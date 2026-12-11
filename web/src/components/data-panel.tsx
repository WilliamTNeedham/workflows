/// docs/web/components/data-panel.md
import { useCallback, useMemo, useState, type KeyboardEvent } from "react";
import { Button } from "@uiwork/button/button";
import { ButtonGroup } from "@uiwork/button-group/button-group";
import type { ColumnRequest } from "../column-actions";
import { Spinner } from "../editors/controls";
import type { Spot } from "../editors/popover";
import { count, problemLine, summaryText } from "../format";
import { ActionsMenu, ColumnMenu, ExpandMenu, ListMenu, TypeMenu, type MenuActions, type MenuTarget } from "../data/column-menu";
import { useRows } from "../data/use-rows";
import { useAppState, useController } from "../store-react";
import { DataGrid, type HeaderActions } from "./data-grid";
import type { BottomTab } from "../store";
import { ConsolePanel } from "./console-panel";
import { MessagesPanel } from "./messages-panel";
import "../data/data.css";

const NO_SELECTION = "Select a tool to preview its data.";
const LOADING = "Loading preview…";
const NO_DATA = "No data to show.";
const PREVIEW = "Preview";

type Open = { kind: "column" | "actions" | "types" | "expand" | "list"; target: MenuTarget } | null;

function Notice({ children, tone = "muted", busy = false }: { children: string; tone?: "muted" | "invalid"; busy?: boolean }) {
  return (
    <div className={tone === "invalid" ? "grid-notice invalid" : "grid-notice"} role={tone === "invalid" ? "alert" : "status"}>
      {busy ? <Spinner label={children} /> : null}
      <p>{children}</p>
    </div>
  );
}

export function DataPanel() {
  const controller = useController();
  const data = useAppState((state) => state.data);
  const tab = useAppState((state) => state.bottomTab);
  const messages = useAppState((state) => state.messages);
  const tools = useAppState((state) => state.tools);
  const workflow = useAppState((state) => state.doc.workflow);
  const registry = useAppState((state) => state.registry);
  const [open, setOpen] = useState<Open>(null);
  const [renaming, setRenaming] = useState<number | null>(null);

  const node = workflow.nodes.find((candidate) => candidate.id === data.node);
  const tool = node ? tools.get(node.tool) : undefined;
  const frame = data.port !== null ? data.frames[data.port] : undefined;
  const ports = Object.keys(data.frames);
  const { rowAt, onRange } = useRows(data.node, data.port, frame, data.full);
  const editable = tool !== undefined && data.port !== null && tool.outputs.some((port) => port.name === data.port);

  const nodeId = data.node;
  const port = data.port;
  const actions = useMemo<HeaderActions | null>(() => {
    if (!editable || frame === undefined || nodeId === null || port === null) {
      return null;
    }
    const show = (kind: "column" | "actions" | "types" | "expand" | "list") => (index: number, spot: Spot) => {
      const column = frame.columns[index];
      if (column !== undefined) {
        setOpen({ kind: kind === "expand" ? (column.nested === "record" ? "expand" : "list") : kind, target: { node: nodeId, port, column, spot } });
      }
    };
    return {
      onMenu: show("column"),
      onActions: show("actions"),
      onTypes: show("types"),
      onExpand: (index, spot) => {
        const column = frame.columns[index];
        if (column?.nested === "json") {
          controller.applyColumn(nodeId, port, { kind: "parse_json", field: column.name });
        } else {
          show("expand")(index, spot);
        }
      },
      onRename: (index, name) => {
        const column = frame.columns[index];
        if (column !== undefined) {
          controller.applyColumn(nodeId, port, { kind: "rename", field: column.name, name });
        }
      },
      renaming,
      onRenaming: setRenaming,
    };
  }, [editable, frame, nodeId, port, renaming, controller]);

  const menuActions = useMemo<MenuActions | null>(() => {
    if (open === null) {
      return null;
    }
    const { node: owner, port: through, column } = open.target;
    const index = frame?.columns.findIndex((candidate) => candidate.name === column.name) ?? -1;
    return {
      request: (request: ColumnRequest) => controller.applyColumn(owner, through, request),
      rename: () => setRenaming(index >= 0 ? index : null),
      close: () => setOpen(null),
    };
  }, [open, frame, controller]);

  const label = (name: string) => tool?.outputs.find((candidate) => candidate.name === name)?.label ?? tool?.inputs.find((candidate) => candidate.name === name)?.label ?? name;

  const state = useMemo(() => {
    if (data.node === null || data.status === "loading") {
      return data.status === "loading" ? LOADING : "";
    }
    if (frame === undefined) {
      return "";
    }
    const size = count(frame.columns.length) + (frame.columns.length === 1 ? " column" : " columns");
    const note = problemLine(data.problem, data.node);
    if (data.full) {
      return summaryText([count(frame.height) + (frame.height === 1 ? " row" : " rows"), size, "full run", note]);
    }
    const rows = frame.height >= data.limit ? "first " + count(data.limit) + " rows" : count(frame.height) + (frame.height === 1 ? " row" : " rows");
    return summaryText([PREVIEW, rows, size, note]);
  }, [data, frame]);

  let body;
  if (tab === "messages") {
    body = <MessagesPanel />;
  } else if (tab === "console") {
    body = <ConsolePanel />;
  } else if (data.node === null) {
    body = <Notice>{NO_SELECTION}</Notice>;
  } else if (data.status === "loading") {
    body = (
      <Notice busy>{LOADING}</Notice>
    );
  } else if (frame === undefined) {
    body = data.problem !== null ? <Notice tone="invalid">{problemLine(data.problem, data.node)}</Notice> : <Notice>{NO_DATA}</Notice>;
  } else {
    body = <DataGrid columns={frame.columns} height={frame.height} rowAt={rowAt} onRange={onRange} icons={registry?.type_icons ?? {}} labels={registry?.types.labels ?? {}} actions={actions} />;
  }

  const worst = messages.some((message) => message.level === "error") ? "error" : messages.some((message) => message.level === "warning") ? "warning" : "";
  const tabs: Array<{ id: BottomTab; label: string }> = [
    { id: "data", label: "Data" },
    { id: "messages", label: "Messages" },
    { id: "console", label: "Console" },
  ];
  const Menu = open === null ? null : open.kind === "column" ? ColumnMenu : open.kind === "actions" ? ActionsMenu : open.kind === "types" ? TypeMenu : open.kind === "expand" ? ExpandMenu : ListMenu;
  const move = useCallback(
    (event: KeyboardEvent<HTMLElement>) => {
      if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
        const order = tabs.map((entry) => entry.id);
        const step = event.key === "ArrowRight" ? 1 : order.length - 1;
        controller.setBottomTab(order[(order.indexOf(tab) + step) % order.length] ?? "data");
      }
    },
    [controller, tab, tabs],
  );

  return (
    <div className="data-panel">
      {ports.length > 1 && tab === "data" ? (
        <div className="data-bar">
          <ButtonGroup label="Output">
            {ports.map((name) => (
              <Button key={name} pressed={name === data.port} onClick={() => controller.setPort(name)}>
                {label(name)}
              </Button>
            ))}
          </ButtonGroup>
        </div>
      ) : null}
      <div className="data-body" role="tabpanel" id="data-tabpanel" aria-label={tabs.find((entry) => entry.id === tab)?.label ?? "Data"}>
        {body}
      </div>
      <footer className="data-status">
        <div className="data-tabs" role="tablist" aria-label="Results" onKeyDown={move}>
          {tabs.map((entry) => (
            <button key={entry.id} type="button" role="tab" className="data-tab" aria-selected={tab === entry.id} aria-controls="data-tabpanel" tabIndex={tab === entry.id ? 0 : -1} onClick={() => controller.setBottomTab(entry.id)}>
              {entry.label}
              {entry.id === "messages" && messages.length > 0 ? <span className={worst === "" ? "tab-count" : "tab-count " + worst}>{messages.length}</span> : null}
            </button>
          ))}
        </div>
        <span className="data-state" role="status">
          {tab === "data" ? state : ""}
        </span>
      </footer>
      {Menu !== null && open !== null && menuActions !== null ? <Menu key={open.kind + open.target.column.name} target={open.target} actions={menuActions} /> : null}
    </div>
  );
}
