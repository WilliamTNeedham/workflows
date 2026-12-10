/// docs/web/editors/menu.md
import { useEffect, useRef, useState, type KeyboardEvent, type RefObject } from "react";
import { Svg } from "../components/glyph";
import { Icon } from "./controls";
import { Popover, type Spot } from "./popover";

export type MenuEntry =
  | {
      kind: "item";
      label: string;
      svg?: string;
      detail?: string;
      onSelect?: () => void;
      items?: MenuEntry[];
      disabled?: boolean;
      current?: boolean;
    }
  | { kind: "separator" }
  | { kind: "heading"; label: string };

export function item(label: string, onSelect: () => void, svg?: string, extra: { disabled?: boolean; current?: boolean; detail?: string } = {}): MenuEntry {
  return { kind: "item", label, onSelect, svg, ...extra };
}

export function submenu(label: string, items: MenuEntry[], svg?: string): MenuEntry {
  return { kind: "item", label, items, svg };
}

export const SEPARATOR: MenuEntry = { kind: "separator" };

const OPEN_DELAY = 140;

interface MenuListProps {
  entries: MenuEntry[];
  label: string;
  onDone: () => void;
  autoFocus?: boolean;
}

function focusables(list: HTMLElement | null): HTMLElement[] {
  return [...(list?.querySelectorAll<HTMLElement>(":scope > .menu-slot > [role='menuitem']:not([aria-disabled='true'])") ?? [])];
}

export function MenuList({ entries, label, onDone, autoFocus = true }: MenuListProps) {
  const list = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState<number | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const rows = useRef(new Map<number, HTMLButtonElement>());

  useEffect(() => {
    if (autoFocus) {
      (focusables(list.current)[0] ?? list.current)?.focus({ preventScroll: true });
    }
    return () => window.clearTimeout(timer.current);
  }, [autoFocus]);

  const move = (step: number) => {
    const all = focusables(list.current);
    if (all.length === 0) {
      return;
    }
    const index = all.indexOf(document.activeElement as HTMLElement);
    const next = index < 0 ? (step > 0 ? 0 : all.length - 1) : (index + step + all.length) % all.length;
    all[next]?.focus();
  };

  const keys = (event: KeyboardEvent<HTMLDivElement>) => {
    switch (event.key) {
      case "ArrowDown":
        event.preventDefault();
        move(1);
        break;
      case "ArrowUp":
        event.preventDefault();
        move(-1);
        break;
      case "Home":
        event.preventDefault();
        focusables(list.current)[0]?.focus();
        break;
      case "End":
        event.preventDefault();
        focusables(list.current).at(-1)?.focus();
        break;
      default:
        if (event.key.length === 1 && /\S/.test(event.key) && !event.ctrlKey && !event.metaKey) {
          const all = focusables(list.current);
          const start = all.indexOf(document.activeElement as HTMLElement) + 1;
          const ordered = [...all.slice(start), ...all.slice(0, start)];
          ordered.find((node) => (node.textContent ?? "").trim().toLowerCase().startsWith(event.key.toLowerCase()))?.focus();
        }
    }
  };

  const hover = (index: number, entry: MenuEntry) => {
    window.clearTimeout(timer.current);
    rows.current.get(index)?.focus({ preventScroll: true });
    if (entry.kind === "item" && entry.items !== undefined && !entry.disabled) {
      timer.current = window.setTimeout(() => setOpen(index), OPEN_DELAY);
    } else {
      timer.current = window.setTimeout(() => setOpen(null), OPEN_DELAY);
    }
  };

  return (
    <div ref={list} className="menu-list" role="menu" aria-label={label} tabIndex={-1} onKeyDown={keys}>
      {entries.map((entry, index) => {
        if (entry.kind === "separator") {
          return <div key={index} className="menu-rule" role="separator" />;
        }
        if (entry.kind === "heading") {
          return (
            <div key={index} className="menu-heading" role="presentation">
              {entry.label}
            </div>
          );
        }
        const nested = entry.items !== undefined;
        const classes = ["menu-item"];
        if (entry.current) classes.push("current");
        return (
          <div key={index} className="menu-slot" role="none">
            <button
              ref={(node) => {
                if (node === null) rows.current.delete(index);
                else rows.current.set(index, node);
              }}
              type="button"
              role="menuitem"
              tabIndex={-1}
              aria-haspopup={nested ? "menu" : undefined}
              aria-expanded={nested ? open === index : undefined}
              aria-disabled={entry.disabled ? true : undefined}
              className={classes.join(" ")}
              onPointerEnter={() => hover(index, entry)}
              onClick={() => {
                if (entry.disabled) return;
                if (nested) {
                  setOpen(index);
                  return;
                }
                onDone();
                entry.onSelect?.();
              }}
              onKeyDown={(event) => {
                if (nested && (event.key === "ArrowRight" || event.key === "Enter" || event.key === " ")) {
                  event.preventDefault();
                  event.stopPropagation();
                  setOpen(index);
                }
              }}
            >
              <span className="menu-icon">{entry.svg !== undefined ? <Svg svg={entry.svg} /> : null}</span>
              <span className="menu-label">{entry.label}</span>
              {entry.detail !== undefined ? <span className="menu-detail">{entry.detail}</span> : null}
              {entry.current ? <Icon name="checkMark" className="menu-check" /> : null}
              {nested ? <Icon name="chevronRight" className="menu-arrow" /> : null}
            </button>
            {nested && open === index ? (
              <Submenu
                anchor={{ current: rows.current.get(index) ?? null }}
                label={entry.label}
                entries={entry.items ?? []}
                onDone={onDone}
                onBack={() => {
                  setOpen(null);
                  rows.current.get(index)?.focus();
                }}
              />
            ) : null}
          </div>
        );
      })}
    </div>
  );
}

interface SubmenuProps {
  anchor: RefObject<HTMLElement | null>;
  label: string;
  entries: MenuEntry[];
  onDone: () => void;
  onBack: () => void;
}

function Submenu({ anchor, label, entries, onDone, onBack }: SubmenuProps) {
  return (
    <Popover anchor={anchor} placement="right" label={label} role="presentation" className="menu-popover" grab="none" onClose={onBack}>
      <div
        onKeyDown={(event) => {
          if (event.key === "ArrowLeft") {
            event.preventDefault();
            event.stopPropagation();
            onBack();
          }
        }}
      >
        <MenuList entries={entries} label={label} onDone={onDone} />
      </div>
    </Popover>
  );
}

export interface MenuPopoverProps {
  anchor: RefObject<HTMLElement | null> | Spot;
  entries: MenuEntry[];
  label: string;
  onClose: () => void;
  className?: string;
}

export function MenuPopover({ anchor, entries, label, onClose, className }: MenuPopoverProps) {
  return (
    <Popover anchor={anchor} label={label} role="presentation" className={className ? "menu-popover " + className : "menu-popover"} grab="none" onClose={onClose}>
      <MenuList entries={entries} label={label} onDone={onClose} />
    </Popover>
  );
}

export function spotAt(element: HTMLElement | null): Spot {
  const box = element?.getBoundingClientRect();
  return box === undefined ? { x: 0, y: 0, width: 0, height: 0 } : { x: box.left, y: box.top, width: box.width, height: box.height };
}
