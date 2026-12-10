/// docs/web/components/splitter.md
import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

const KEY_STEP = 16;

export interface SplitterProps {
  axis: "x" | "y";
  label: string;
  onResize: (delta: number) => void;
}

export function Splitter({ axis, label, onResize }: SplitterProps) {
  const last = useRef<number | null>(null);
  const [active, setActive] = useState(false);
  const read = (event: PointerEvent) => (axis === "x" ? event.clientX : event.clientY);
  const onKey = (event: KeyboardEvent) => {
    const keys = axis === "x" ? ["ArrowLeft", "ArrowRight"] : ["ArrowUp", "ArrowDown"];
    const index = keys.indexOf(event.key);
    if (index >= 0) {
      event.preventDefault();
      onResize((index === 0 ? -1 : 1) * KEY_STEP);
    }
  };
  return (
    <div
      className={"splitter splitter-" + axis + (active ? " dragging" : "")}
      role="separator"
      aria-label={label}
      aria-orientation={axis === "x" ? "vertical" : "horizontal"}
      tabIndex={0}
      onKeyDown={onKey}
      onPointerDown={(event) => {
        last.current = read(event);
        setActive(true);
        event.currentTarget.setPointerCapture(event.pointerId);
      }}
      onPointerMove={(event) => {
        if (last.current !== null) {
          const now = read(event);
          onResize(now - last.current);
          last.current = now;
        }
      }}
      onPointerUp={() => {
        last.current = null;
        setActive(false);
      }}
      onPointerCancel={() => {
        last.current = null;
        setActive(false);
      }}
    />
  );
}
