/// docs/web/components/context-menu.md
import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import type { IconName } from "../icons";
import { Glyph } from "./glyph";

export interface MenuRow {
  label: string;
  icon?: IconName;
  hint?: string;
  disabled?: boolean;
  separatorBefore?: boolean;
  run: () => void;
}

export interface ContextMenuProps {
  x: number;
  y: number;
  label: string;
  rows: readonly MenuRow[];
  onClose: () => void;
}

const EDGE = 8;

function enabledIndexes(rows: readonly MenuRow[]): number[] {
  return rows.flatMap((row, index) => (row.disabled ? [] : [index]));
}

export function ContextMenu({ x, y, label, rows, onClose }: ContextMenuProps) {
  const list = useRef<HTMLDivElement>(null);
  const [place, setPlace] = useState({ x, y });
  const [active, setActive] = useState<number>(-1);

  useLayoutEffect(() => {
    const element = list.current;
    if (element === null) {
      return;
    }
    const box = element.getBoundingClientRect();
    setPlace({
      x: Math.max(EDGE, Math.min(x, window.innerWidth - box.width - EDGE)),
      y: Math.max(EDGE, Math.min(y, window.innerHeight - box.height - EDGE)),
    });
    element.focus({ preventScroll: true });
  }, [x, y]);

  useEffect(() => {
    const away = (event: Event) => {
      if (!(event.target instanceof Node) || !list.current?.contains(event.target)) {
        onClose();
      }
    };
    window.addEventListener("pointerdown", away, true);
    window.addEventListener("blur", onClose);
    window.addEventListener("wheel", away, { capture: true, passive: true });
    window.addEventListener("resize", onClose);
    return () => {
      window.removeEventListener("pointerdown", away, true);
      window.removeEventListener("blur", onClose);
      window.removeEventListener("wheel", away, true);
      window.removeEventListener("resize", onClose);
    };
  }, [onClose]);

  const choose = (row: MenuRow | undefined) => {
    if (row === undefined || row.disabled) {
      return;
    }
    onClose();
    row.run();
  };

  const onKey = (event: KeyboardEvent) => {
    const order = enabledIndexes(rows);
    const at = order.indexOf(active);
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive(order[at < 0 ? (step > 0 ? 0 : order.length - 1) : (at + step + order.length) % order.length] ?? -1);
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      setActive((event.key === "Home" ? order[0] : order[order.length - 1]) ?? -1);
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      choose(rows[active]);
    } else if (event.key === "Escape" || event.key === "Tab") {
      event.preventDefault();
      event.stopPropagation();
      onClose();
    }
  };

  const style: CSSProperties = { insetInlineStart: place.x, insetBlockStart: place.y };
  return createPortal(
    <div ref={list} className="ctx" role="menu" aria-label={label} tabIndex={-1} style={style} onKeyDown={onKey} onContextMenu={(event) => event.preventDefault()}>
      {rows.map((row, index) => (
        <div key={row.label} className="ctx-slot">
          {row.separatorBefore ? <div className="ctx-separator" role="separator" /> : null}
          <button
            type="button"
            role="menuitem"
            className={index === active ? "ctx-item active" : "ctx-item"}
            aria-disabled={row.disabled ? true : undefined}
            tabIndex={-1}
            onPointerEnter={() => !row.disabled && setActive(index)}
            onClick={() => choose(row)}
          >
            <span className="ctx-icon">{row.icon ? <Glyph name={row.icon} /> : null}</span>
            <span className="ctx-label">{row.label}</span>
            <span className="ctx-hint">{row.hint}</span>
          </button>
        </div>
      ))}
    </div>,
    document.body,
  );
}
