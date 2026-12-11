/// docs/web/components/console-panel.md
import { useLayoutEffect, useMemo, useRef } from "react";
import { Button } from "@uiwork/button/button";
import { ButtonGroup } from "@uiwork/button-group/button-group";
import type { LogLevel, LogRecord } from "../protocol";
import type { ConsoleFilter } from "../store";
import { useAppState, useController } from "../store-react";
import { titleOf } from "../workflow";
import "../data/data.css";

const EMPTY = "Nothing logged yet.";
const NEAR_BOTTOM = 24;
const RANK: Record<LogLevel, number> = { debug: 0, info: 1, warning: 2, error: 3, critical: 4 };
const FILTERS: Array<{ id: ConsoleFilter; label: string; least: number }> = [
  { id: "all", label: "All", least: 0 },
  { id: "info", label: "Info", least: 1 },
  { id: "warning", label: "Warnings", least: 2 },
  { id: "error", label: "Errors", least: 3 },
];

function clock(at: string): string {
  const moment = new Date(at);
  const pad = (value: number, width = 2) => String(value).padStart(width, "0");
  return pad(moment.getHours()) + ":" + pad(moment.getMinutes()) + ":" + pad(moment.getSeconds()) + "." + pad(moment.getMilliseconds(), 3);
}

function facts(record: LogRecord): string {
  const parts: string[] = [];
  if (record.rows !== null) {
    parts.push(record.rows.toLocaleString() + (record.rows === 1 ? " row" : " rows"));
  }
  if (record.seconds !== null) {
    parts.push(record.seconds.toFixed(3) + " s");
  }
  return parts.join(" · ");
}

export function ConsolePanel() {
  const controller = useController();
  const records = useAppState((state) => state.console);
  const filter = useAppState((state) => state.consoleFilter);
  const workflow = useAppState((state) => state.doc.workflow);
  const tools = useAppState((state) => state.tools);
  const list = useRef<HTMLOListElement>(null);
  const stick = useRef(true);

  const least = FILTERS.find((entry) => entry.id === filter)?.least ?? 0;
  const shown = useMemo(() => records.filter((record) => RANK[record.level] >= least), [records, least]);

  useLayoutEffect(() => {
    const element = list.current;
    if (element !== null && stick.current) {
      element.scrollTop = element.scrollHeight;
    }
  }, [shown]);

  return (
    <div className="console">
      <div className="console-bar">
        <ButtonGroup label="Show">
          {FILTERS.map((entry) => (
            <Button key={entry.id} pressed={entry.id === filter} onClick={() => controller.setConsoleFilter(entry.id)}>
              {entry.label}
            </Button>
          ))}
        </ButtonGroup>
        <Button onClick={() => controller.clearConsole()} disabled={records.length === 0}>
          Clear
        </Button>
      </div>
      {shown.length === 0 ? (
        <div className="grid-notice">
          <p>{EMPTY}</p>
        </div>
      ) : (
        <ol
          ref={list}
          className="console-lines"
          aria-label="Console"
          aria-live="polite"
          onScroll={(event) => {
            const element = event.currentTarget;
            stick.current = element.scrollHeight - element.scrollTop - element.clientHeight < NEAR_BOTTOM;
          }}
        >
          {shown.map((record, index) => {
            const node = record.node === "" ? undefined : workflow.nodes.find((candidate) => candidate.id === record.node);
            const where = node ? titleOf(node, tools.get(node.tool)) : record.step;
            const summary = facts(record);
            return (
              <li key={index} className={"console-line " + record.level}>
                <time className="console-time" dateTime={record.at}>
                  {clock(record.at)}
                </time>
                <span className="message-dot" role="img" aria-label={record.level} />
                <span className="console-event">{record.event}</span>
                {where !== "" ? (
                  <button type="button" className="message-node" disabled={node === undefined} onClick={() => node && controller.reveal(node.id)}>
                    {where}
                  </button>
                ) : (
                  <span />
                )}
                <span className="console-text">
                  {record.text}
                  {summary !== "" ? <span className="console-facts">{summary}</span> : null}
                  {record.failure !== null ? (
                    <details className="console-failure">
                      <summary>{record.failure.kind + ": " + record.failure.text}</summary>
                      <pre>{record.failure.trace.join("\n")}</pre>
                    </details>
                  ) : null}
                </span>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
