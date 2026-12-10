/// docs/web/editors/expression-editor.md
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { fieldReference } from "../formula";
import type { ExpressionCheck, FormulaFunction } from "../protocol";
import { Icon } from "./controls";
import { useEditor } from "./context";
import { SelectList, type Option } from "./select";

const TOKENS = new RegExp(
  [
    "(\\/\\/[^\\n]*)",
    "(\"(?:[^\"]|\"\")*\"?|'(?:[^']|'')*'?)",
    "(\\[(?:[^\\]]|\\]\\])*\\]?)",
    "(\\b\\d[\\d.]*(?:[eE][+-]?\\d+)?)",
    "(\\b[A-Za-z_][A-Za-z0-9_]*(?=\\s*\\())",
    "(\\b(?:and|or|not|true|false|null)\\b)",
  ].join("|"),
  "gi",
);
const CLASSES = ["tok-comment", "tok-string", "tok-field", "tok-number", "tok-function", "tok-keyword"] as const;
const VALIDATE_DELAY = 250;
const PLACEHOLDER = "[Amount] > 100 AND Contains([Region], 'North')";

export function highlight(source: string): ReactNode[] {
  const parts: ReactNode[] = [];
  let last = 0;
  for (const match of source.matchAll(TOKENS)) {
    const start = match.index ?? 0;
    if (start > last) {
      parts.push(source.slice(last, start));
    }
    const slot = match.findIndex((group, index) => index > 0 && group !== undefined) - 1;
    parts.push(
      <span key={start} className={CLASSES[slot]}>
        {match[0]}
      </span>,
    );
    last = start + match[0].length;
  }
  if (last < source.length) {
    parts.push(source.slice(last));
  }
  return parts;
}

function arguments_(fn: FormulaFunction): string {
  if (fn.maximum === null) {
    return fn.minimum + "+ args";
  }
  if (fn.maximum === 0) {
    return "no args";
  }
  return fn.minimum === fn.maximum ? fn.minimum + (fn.minimum === 1 ? " arg" : " args") : fn.minimum + "–" + fn.maximum + " args";
}

export interface ExpressionEditorProps {
  value: string;
  onChange: (value: string) => void;
  columns: string[];
  rowReferences: boolean;
  label: string;
  rows?: number;
}

export function ExpressionEditor({ value, onChange, columns, rowReferences, label, rows = 4 }: ExpressionEditorProps) {
  const { validate, functions } = useEditor();
  const area = useRef<HTMLTextAreaElement>(null);
  const mirror = useRef<HTMLPreElement>(null);
  const caret = useRef<number | null>(null);
  const fieldButton = useRef<HTMLButtonElement>(null);
  const functionButton = useRef<HTMLButtonElement>(null);
  const [menu, setMenu] = useState<"field" | "function" | null>(null);
  const [check, setCheck] = useState<ExpressionCheck | null>(null);
  const sequence = useRef(0);
  const key = columns.join("\u0000");

  useEffect(() => {
    sequence.current += 1;
    const mine = sequence.current;
    if (value.trim() === "") {
      setCheck(null);
      return;
    }
    const timer = window.setTimeout(() => {
      void validate(value, columns, rowReferences).then((result) => {
        if (mine === sequence.current) {
          setCheck(result);
        }
      });
    }, VALIDATE_DELAY);
    return () => window.clearTimeout(timer);
  }, [value, key, rowReferences]);

  useLayoutEffect(() => {
    const at = caret.current;
    if (at !== null && area.current !== null) {
      area.current.setSelectionRange(at, at);
      caret.current = null;
    }
  }, [value]);

  const insert = (text: string) => {
    const element = area.current;
    const from = element?.selectionStart ?? value.length;
    const to = element?.selectionEnd ?? value.length;
    caret.current = from + text.length;
    onChange(value.slice(0, from) + text + value.slice(to));
    window.setTimeout(() => element?.focus(), 0);
  };

  const fieldOptions = useMemo<Option[]>(() => columns.map((name) => ({ value: name, label: name })), [columns]);
  const functionOptions = useMemo<Option[]>(
    () => functions.map((fn) => ({ value: fn.name, label: fn.name, detail: arguments_(fn), group: fn.category })),
    [functions],
  );
  const grouped = useMemo(() => [...functionOptions].sort((a, b) => (a.group ?? "").localeCompare(b.group ?? "") || a.label.localeCompare(b.label)), [functionOptions]);

  const status =
    check === null ? null : check.valid ? (
      <span className="expr-status valid">
        <Icon name="checkMark" />
        Valid expression
      </span>
    ) : (
      <span className="expr-status invalid" role="alert">
        {check.problem?.text}
      </span>
    );

  return (
    <div className="expr">
      <div className="expr-box" style={{ "--expr-rows": rows } as CSSProperties}>
        <pre ref={mirror} className="expr-mirror" aria-hidden="true">
          {highlight(value)}
          {"​"}
        </pre>
        <textarea
          ref={area}
          className="expr-input"
          aria-label={label}
          spellCheck={false}
          placeholder={PLACEHOLDER}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onScroll={(event) => {
            if (mirror.current !== null) {
              mirror.current.scrollTop = event.currentTarget.scrollTop;
            }
          }}
        />
      </div>
      <div className="expr-tools">
        <button ref={fieldButton} type="button" className="chip" aria-haspopup="listbox" aria-expanded={menu === "field"} disabled={columns.length === 0} onClick={() => setMenu(menu === "field" ? null : "field")}>
          Insert field
          <Icon name="chevronDown" />
        </button>
        <button ref={functionButton} type="button" className="chip" aria-haspopup="listbox" aria-expanded={menu === "function"} onClick={() => setMenu(menu === "function" ? null : "function")}>
          Insert function
          <Icon name="chevronDown" />
        </button>
        <span className="expr-spacer" />
        {status}
      </div>
      {menu === "field" ? (
        <SelectList
          anchor={fieldButton}
          label="Insert field"
          value=""
          options={fieldOptions}
          searchable
          onClose={() => setMenu(null)}
          onPick={(name) => {
            setMenu(null);
            insert(fieldReference(name));
          }}
        />
      ) : null}
      {menu === "function" ? (
        <SelectList
          anchor={functionButton}
          label="Insert function"
          value=""
          options={grouped}
          searchable
          onClose={() => setMenu(null)}
          onPick={(name) => {
            setMenu(null);
            insert(name + "(");
          }}
        />
      ) : null}
    </div>
  );
}
