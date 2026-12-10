/// docs/web/editors/controls.md
import { forwardRef, useEffect, useRef, useState, type ChangeEvent, type InputHTMLAttributes, type KeyboardEvent, type MouseEvent, type ReactNode, type Ref } from "react";
import { Svg } from "../components/glyph";
import { EDITOR_ICONS, type EditorIcon } from "./icons";

export function Icon({ name, className }: { name: EditorIcon; className?: string }) {
  return <Svg svg={EDITOR_ICONS[name]} className={className} />;
}

export interface TextInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "onChange" | "value"> {
  value: string;
  onChange: (value: string) => void;
  mono?: boolean;
}

export const TextInput = forwardRef(function TextInput({ value, onChange, mono, className, ...rest }: TextInputProps, ref: Ref<HTMLInputElement>) {
  const classes = ["field-input"];
  if (mono) classes.push("mono");
  if (className) classes.push(className);
  return <input ref={ref} type="text" spellCheck={false} autoComplete="off" {...rest} className={classes.join(" ")} value={value} onChange={(event: ChangeEvent<HTMLInputElement>) => onChange(event.target.value)} />;
});

export interface NumberInputProps {
  value: number | null;
  onChange: (value: number) => void;
  minimum?: number | null;
  integer: boolean;
  label: string;
  className?: string;
}

const STEP_BIG = 10;

export function NumberInput({ value, onChange, minimum = null, integer, label, className }: NumberInputProps) {
  const [text, setText] = useState(value === null ? "" : String(value));
  const [editing, setEditing] = useState(false);
  useEffect(() => {
    if (!editing) {
      setText(value === null ? "" : String(value));
    }
  }, [value, editing]);
  const accept = (raw: string): number | null => {
    const parsed = integer ? Number.parseInt(raw, 10) : Number.parseFloat(raw);
    if (Number.isNaN(parsed) || !Number.isFinite(parsed)) {
      return null;
    }
    return minimum !== null ? Math.max(minimum, parsed) : parsed;
  };
  const step = (delta: number) => {
    const next = (accept(text) ?? value ?? 0) + delta;
    const clamped = minimum !== null ? Math.max(minimum, next) : next;
    setText(String(clamped));
    onChange(clamped);
  };
  const keys = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      event.preventDefault();
      step((event.key === "ArrowUp" ? 1 : -1) * (event.shiftKey ? STEP_BIG : 1));
    }
  };
  return (
    <div className={className ? "number-input " + className : "number-input"}>
      <input
        type="text"
        inputMode={integer ? "numeric" : "decimal"}
        aria-label={label}
        className="field-input"
        value={text}
        onFocus={() => setEditing(true)}
        onBlur={() => {
          setEditing(false);
          const accepted = accept(text);
          if (accepted !== null && accepted !== value) {
            onChange(accepted);
          }
        }}
        onKeyDown={keys}
        onChange={(event) => {
          setText(event.target.value);
          const accepted = accept(event.target.value);
          if (accepted !== null && /^-?\d*\.?\d*$/.test(event.target.value) && accepted !== value) {
            onChange(accepted);
          }
        }}
      />
      <span className="number-steps">
        <button type="button" tabIndex={-1} aria-label={"Increase " + label} onClick={() => step(1)}>
          <Icon name="chevronDown" className="up" />
        </button>
        <button type="button" tabIndex={-1} aria-label={"Decrease " + label} onClick={() => step(-1)}>
          <Icon name="chevronDown" />
        </button>
      </span>
    </div>
  );
}

export interface CheckProps {
  checked: boolean;
  indeterminate?: boolean;
  onChange: (checked: boolean) => void;
  children?: ReactNode;
  label?: string;
  className?: string;
  disabled?: boolean;
}

export function Check({ checked, indeterminate = false, onChange, children, label, className, disabled }: CheckProps) {
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (input.current !== null) {
      input.current.indeterminate = indeterminate;
    }
  }, [indeterminate]);
  return (
    <label className={className ? "check " + className : "check"}>
      <input ref={input} type="checkbox" aria-label={label} disabled={disabled} checked={checked} onChange={(event) => onChange(event.target.checked)} />
      <span className="check-box" aria-hidden="true">
        <Icon name={indeterminate ? "minus" : "checkMark"} />
      </span>
      {children === undefined ? null : <span className="check-text">{children}</span>}
    </label>
  );
}

export interface IconButtonProps {
  icon: EditorIcon;
  label: string;
  onClick: (event: MouseEvent<HTMLButtonElement>) => void;
  disabled?: boolean;
  className?: string;
  flip?: boolean;
}

export function IconButton({ icon, label, onClick, disabled, className, flip }: IconButtonProps) {
  const classes = ["icon-button"];
  if (flip) classes.push("flip");
  if (className) classes.push(className);
  return (
    <button type="button" className={classes.join(" ")} aria-label={label} title={label} disabled={disabled} onClick={onClick}>
      <Icon name={icon} />
    </button>
  );
}

export function Caption({ children }: { children: ReactNode }) {
  return <div className="caption">{children}</div>;
}

export function Spinner({ label }: { label: string }) {
  return <span className="spinner" role="status" aria-label={label} />;
}
