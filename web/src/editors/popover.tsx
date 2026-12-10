/// docs/web/editors/popover.md
import { useEffect, useLayoutEffect, useRef, type CSSProperties, type KeyboardEvent, type ReactNode, type RefObject } from "react";

export type Placement = "below" | "right";

export interface Spot {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface PopoverProps {
  anchor: RefObject<HTMLElement | null> | Spot;
  onClose: () => void;
  placement?: Placement;
  matchWidth?: boolean;
  grab?: "panel" | "none";
  className?: string;
  label: string;
  role?: string;
  children: ReactNode;
}

const MARGIN = 8;
const GAP = 4;
const OVERLAP = 6;
const stack: Array<() => void> = [];

function rectOf(anchor: PopoverProps["anchor"]): Spot {
  if ("current" in anchor) {
    const box = anchor.current?.getBoundingClientRect();
    return box === undefined ? { x: 0, y: 0, width: 0, height: 0 } : { x: box.left, y: box.top, width: box.width, height: box.height };
  }
  return anchor;
}

function clamp(value: number, low: number, high: number): number {
  return Math.max(low, Math.min(value, Math.max(low, high)));
}

function place(element: HTMLElement, spot: Spot, placement: Placement, matchWidth: boolean): void {
  element.style.maxHeight = "";
  element.style.maxWidth = window.innerWidth - 2 * MARGIN + "px";
  if (matchWidth) {
    element.style.minWidth = spot.width + "px";
  }
  const width = element.offsetWidth;
  const height = element.offsetHeight;
  if (placement === "right") {
    const fitsRight = spot.x + spot.width + GAP + width <= window.innerWidth - MARGIN;
    const left = fitsRight ? spot.x + spot.width - OVERLAP : spot.x - width + OVERLAP;
    const top = clamp(spot.y - GAP, MARGIN, window.innerHeight - height - MARGIN);
    element.style.left = clamp(left, MARGIN, window.innerWidth - width - MARGIN) + "px";
    element.style.top = top + "px";
    element.style.maxHeight = window.innerHeight - top - MARGIN + "px";
    return;
  }
  const below = window.innerHeight - (spot.y + spot.height) - GAP - MARGIN;
  const above = spot.y - GAP - MARGIN;
  const flip = height > below && above > below;
  const room = flip ? above : below;
  const used = Math.min(height, room);
  element.style.maxHeight = room + "px";
  element.style.top = (flip ? spot.y - GAP - used : spot.y + spot.height + GAP) + "px";
  element.style.left = clamp(spot.x, MARGIN, window.innerWidth - width - MARGIN) + "px";
}

export function Popover({ anchor, onClose, placement = "below", matchWidth = false, grab = "panel", className, label, role = "dialog", children }: PopoverProps) {
  const element = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose;
  const origin = useRef<Element | null>(document.activeElement);
  const restore = useRef(true);

  useLayoutEffect(() => {
    const node = element.current;
    if (node === null) {
      return;
    }
    node.showPopover();
    const settle = () => place(node, rectOf(anchor), placement, matchWidth);
    settle();
    const watcher = new ResizeObserver(settle);
    watcher.observe(node);
    if (grab === "panel") {
      node.focus({ preventScroll: true });
    }
    return () => watcher.disconnect();
  }, []);

  useEffect(() => {
    const own = element.current;
    const top = () => close.current();
    stack.push(top);
    const outside = (event: PointerEvent) => {
      const target = event.target;
      const node = element.current;
      if (!(target instanceof Node) || node === null || node.contains(target)) {
        return;
      }
      const owner = "current" in anchor ? anchor.current : null;
      if (owner?.contains(target)) {
        return;
      }
      if (target instanceof Element && target.closest("[popover]") !== null && stack[stack.length - 1] !== top) {
        return;
      }
      restore.current = false;
      close.current();
    };
    const escape = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape" && stack[stack.length - 1] === top) {
        event.preventDefault();
        event.stopPropagation();
        close.current();
      }
    };
    const leave = () => {
      restore.current = false;
      close.current();
    };
    document.addEventListener("pointerdown", outside, true);
    document.addEventListener("keydown", escape, true);
    window.addEventListener("resize", leave);
    window.addEventListener("blur", leave);
    return () => {
      stack.splice(stack.indexOf(top), 1);
      document.removeEventListener("pointerdown", outside, true);
      document.removeEventListener("keydown", escape, true);
      window.removeEventListener("resize", leave);
      window.removeEventListener("blur", leave);
      const back = origin.current;
      const held = document.activeElement;
      const free = held === null || held === document.body || (own !== null && own.contains(held));
      if (restore.current && free && back instanceof HTMLElement && back.isConnected) {
        back.focus({ preventScroll: true });
      }
    };
  }, []);

  const swallow = (event: KeyboardEvent) => {
    if (event.key === "Tab" && grab === "panel") {
      const focusable = [...(element.current?.querySelectorAll<HTMLElement>("input, button, [tabindex='0'], select, textarea") ?? [])].filter(
        (node) => !node.hasAttribute("disabled"),
      );
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (first !== undefined && last !== undefined) {
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    }
  };

  const style: CSSProperties = { position: "fixed", inset: "auto", margin: 0 };
  return (
    <div ref={element} popover="manual" role={role} aria-label={label} tabIndex={-1} className={className ? "popover " + className : "popover"} style={style} onKeyDown={swallow}>
      {children}
    </div>
  );
}
