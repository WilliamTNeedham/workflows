/// docs/web/editors/value-list.md
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { Cell } from "../protocol";
import { Check, Icon, Spinner } from "./controls";

export type Value = string | null;

export const SELECT_ALL = "(Select all)";
export const NULL_LABEL = "(null)";
export const BLANK_LABEL = "(blank)";
export const INCOMPLETE = "The list may be incomplete: there are more values than are shown.";

export function asText(cell: Cell): Value {
  if (cell === null) {
    return null;
  }
  return typeof cell === "object" ? JSON.stringify(cell) : String(cell);
}

export function displayValue(value: Value): string {
  if (value === null) {
    return NULL_LABEL;
  }
  return value === "" ? BLANK_LABEL : value;
}

export interface ValueChecklistProps {
  values: Value[];
  checked: ReadonlySet<Value>;
  onChange: (checked: Set<Value>) => void;
  truncated: boolean;
  loading?: boolean;
  label: string;
  className?: string;
  focusSearch?: boolean;
  onSubmit?: () => void;
}

export function ValueChecklist({ values, checked, onChange, truncated, loading = false, label, className, focusSearch = false, onSubmit }: ValueChecklistProps) {
  const [needle, setNeedle] = useState("");
  const body = useRef<HTMLDivElement>(null);
  const search = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (focusSearch) {
      search.current?.focus({ preventScroll: true });
    }
  }, [focusSearch]);
  const filter = needle.trim().toLowerCase();
  const shown = useMemo(() => (filter === "" ? values : values.filter((value) => displayValue(value).toLowerCase().includes(filter))), [values, filter]);
  const every = values.length > 0 && values.every((value) => checked.has(value));
  const none = values.every((value) => !checked.has(value));
  const toggle = (value: Value, on: boolean) => {
    const next = new Set(checked);
    if (on) next.add(value);
    else next.delete(value);
    onChange(next);
  };
  const toggleShown = (on: boolean) => {
    const next = new Set(checked);
    for (const value of shown) {
      if (on) next.add(value);
      else next.delete(value);
    }
    onChange(next);
  };
  const keys = (event: KeyboardEvent) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") {
      return;
    }
    const stops = [...(body.current?.querySelectorAll<HTMLElement>("input[type='text'], input[type='checkbox']") ?? [])];
    const index = stops.indexOf(event.target as HTMLElement);
    if (index < 0) {
      return;
    }
    event.preventDefault();
    stops[Math.max(0, Math.min(stops.length - 1, index + (event.key === "ArrowDown" ? 1 : -1)))]?.focus();
  };
  return (
    <div ref={body} className={className ? "value-list " + className : "value-list"} onKeyDown={keys}>
      <div className="value-search">
        <Icon name="search" />
        <input ref={search} type="text" aria-label={"Search " + label} placeholder="Search" spellCheck={false} value={needle}
          onChange={(event) => setNeedle(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && onSubmit !== undefined) {
              event.preventDefault();
              onSubmit();
            }
          }}
        />
        {needle !== "" ? (
          <button type="button" className="value-clear" aria-label="Clear search" onClick={() => setNeedle("")}>
            <Icon name="dismiss" />
          </button>
        ) : null}
      </div>
      <div className="value-rows" role="group" aria-label={label}>
        {loading ? (
          <div className="value-note">
            <Spinner label="Loading values" /> Loading values…
          </div>
        ) : (
          <>
            <Check className="value-row all" checked={every} indeterminate={!every && !none} onChange={toggleShown}>
              {SELECT_ALL}
            </Check>
            {shown.map((value, index) => (
              <Check key={(value ?? "\u0000") + index} className={value === null || value === "" ? "value-row blank" : "value-row"} checked={checked.has(value)} onChange={(on) => toggle(value, on)}>
                {displayValue(value)}
              </Check>
            ))}
            {shown.length === 0 ? <div className="value-note">{values.length === 0 ? "No values." : "Nothing matches."}</div> : null}
          </>
        )}
      </div>
      {truncated && !loading ? <div className="value-warning">{INCOMPLETE}</div> : null}
    </div>
  );
}
