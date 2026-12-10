/// docs/web/components/data-grid.md
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type KeyboardEvent, type MouseEvent as ReactMouseEvent, type PointerEvent as ReactPointerEvent } from "react";
import { Icon } from "../editors/controls";
import type { Spot } from "../editors/popover";
import { cellText, cellTip, readFonts, textWidth } from "../format";
import type { Cell, Column } from "../protocol";
import { Svg } from "./glyph";
import "../data/data.css";

export const ROW_HEIGHT = 30;
export const HEADER_HEIGHT = 38;
export const GUTTER_WIDTH = 56;
const MIN_COLUMN = 96;
const MAX_COLUMN = 380;
const CELL_PADDING = 28;
const HEADER_CHROME = 30;
const BUTTON_WIDTH = 22;
const OVERSCAN = 8;
const SAMPLE_ROWS = 60;
const SKELETON_WIDTHS = [0.5, 0.7, 0.35, 0.6];

export type Row = Cell[] | null | undefined;

export interface HeaderActions {
  onMenu: (index: number, spot: Spot) => void;
  onActions: (index: number, spot: Spot) => void;
  onTypes: (index: number, spot: Spot) => void;
  onExpand: (index: number, spot: Spot) => void;
  onRename: (index: number, name: string) => void;
  renaming: number | null;
  onRenaming: (index: number | null) => void;
}

export interface DataGridProps {
  columns: Column[];
  height: number;
  rowAt: (index: number) => Row;
  onRange?: (first: number, last: number) => void;
  icons: Record<string, string>;
  labels: Record<string, string>;
  actions: HeaderActions | null;
}

const TYPE_TIP_LIMIT = 60;

function shortType(dtype: string): string {
  return dtype.length > TYPE_TIP_LIMIT ? dtype.slice(0, TYPE_TIP_LIMIT) + "…" : dtype;
}

function headSpot(element: HTMLElement): Spot {
  const head = element.closest<HTMLElement>("[role='columnheader']") ?? element;
  const box = head.getBoundingClientRect();
  return { x: box.left, y: box.top, width: box.width, height: box.height };
}

function fitWidths(columns: Column[], rowAt: (index: number) => Row, height: number, menus: boolean): number[] {
  const fonts = readFonts();
  const sample = Math.min(height, SAMPLE_ROWS);
  return columns.map((column, index) => {
    const chrome = HEADER_CHROME + BUTTON_WIDTH * (menus ? (column.nested !== null ? 2 : 1) : 0);
    let wanted = textWidth(column.name, fonts.head) + chrome + 28;
    for (let row = 0; row < sample; row += 1) {
      const value = rowAt(row)?.[index] ?? null;
      wanted = Math.max(wanted, textWidth(cellText(value, column), fonts.body) + CELL_PADDING);
    }
    return Math.round(Math.min(MAX_COLUMN, Math.max(MIN_COLUMN, wanted)));
  });
}

interface HeadingProps {
  column: Column;
  index: number;
  width: number;
  icon: string;
  tip: string;
  actions: HeaderActions | null;
  onResize: (index: number, width: number) => void;
  onFit: (index: number) => void;
}

function Heading({ column, index, width, icon, tip, actions, onResize, onFit }: HeadingProps) {
  const input = useRef<HTMLInputElement>(null);
  const [draft, setDraft] = useState(column.name);
  const editing = actions !== null && actions.renaming === index;
  const finished = useRef(false);

  useLayoutEffect(() => {
    if (editing) {
      finished.current = false;
      setDraft(column.name);
      input.current?.focus();
      input.current?.select();
    }
  }, [editing]);

  const finish = (commit: boolean) => {
    if (finished.current || actions === null) {
      return;
    }
    finished.current = true;
    const name = draft.trim();
    actions.onRenaming(null);
    if (commit && name !== "" && name !== column.name) {
      actions.onRename(index, name);
    }
  };

  const drag = (event: ReactPointerEvent<HTMLElement>) => {
    event.preventDefault();
    const start = event.clientX;
    const origin = width;
    const target = event.currentTarget;
    target.setPointerCapture(event.pointerId);
    const move = (next: PointerEvent) => onResize(index, Math.max(MIN_COLUMN / 2, origin + next.clientX - start));
    const stop = () => {
      target.removeEventListener("pointermove", move);
      target.removeEventListener("pointerup", stop);
      target.removeEventListener("pointercancel", stop);
    };
    target.addEventListener("pointermove", move);
    target.addEventListener("pointerup", stop);
    target.addEventListener("pointercancel", stop);
  };

  const menu = (event: KeyboardEvent<HTMLElement>) => {
    if (actions !== null && (event.key === "F2" || (event.key === "Enter" && event.target === event.currentTarget))) {
      event.preventDefault();
      actions.onRenaming(index);
    }
    if (actions !== null && event.target === event.currentTarget && (event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey))) {
      event.preventDefault();
      actions.onActions(index, headSpot(event.currentTarget));
    }
  };

  const context = (event: ReactMouseEvent<HTMLElement>) => {
    event.preventDefault();
    if (actions !== null && !editing) {
      actions.onActions(index, { x: event.clientX, y: event.clientY, width: 0, height: 0 });
    }
  };

  return (
    <div className="grid-heading" style={{ width }} role="columnheader" aria-colindex={index + 1} tabIndex={actions === null ? undefined : 0} onKeyDown={menu} onContextMenu={context} title={column.name + " · " + column.dtype}>
      {actions !== null ? (
        <button type="button" className="grid-type" aria-label={"Change type of " + column.name} aria-haspopup="menu" onClick={(event) => actions.onTypes(index, headSpot(event.currentTarget))}>
          <Svg svg={icon} />
        </button>
      ) : (
        <Svg svg={icon} className="grid-type static" />
      )}
      {editing ? (
        <input
          ref={input}
          className="grid-rename"
          aria-label={"Rename " + column.name}
          value={draft}
          spellCheck={false}
          onChange={(event) => setDraft(event.target.value)}
          onBlur={() => finish(true)}
          onKeyDown={(event) => {
            event.stopPropagation();
            if (event.key === "Enter") finish(true);
            if (event.key === "Escape") finish(false);
          }}
        />
      ) : (
        <span className="grid-name" onDoubleClick={() => actions?.onRenaming(index)}>
          {column.name}
        </span>
      )}
      {actions !== null && column.nested !== null ? (
        <button type="button" className="grid-button" aria-label={"Expand " + column.name} aria-haspopup={column.nested === "json" ? undefined : "menu"} onClick={(event) => actions.onExpand(index, headSpot(event.currentTarget))}>
          <Icon name="expand" />
        </button>
      ) : null}
      {actions !== null ? (
        <button type="button" className="grid-button" aria-label={"Menu of " + column.name} aria-haspopup="menu" onClick={(event) => actions.onMenu(index, headSpot(event.currentTarget))}>
          <Icon name="chevronDown" />
        </button>
      ) : null}
      <span className="grid-resizer" role="separator" aria-orientation="vertical" aria-label={"Resize " + column.name} onPointerDown={drag} onDoubleClick={() => onFit(index)} />
    </div>
  );
}

export function DataGrid({ columns, height, rowAt, onRange, icons, labels, actions }: DataGridProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const [top, setTop] = useState(0);
  const [view, setView] = useState(400);
  const [resized, setResized] = useState<Record<number, number>>({});
  const menus = actions !== null;
  const key = columns.map((column) => column.name + "\u0000" + column.dtype).join("\u0001");
  const fitted = useMemo(() => fitWidths(columns, rowAt, height, menus), [key, menus, height === 0]);
  const widths = fitted.map((width, index) => resized[index] ?? width);
  const total = widths.reduce((sum, width) => sum + width, GUTTER_WIDTH);

  useEffect(() => {
    const element = scroller.current;
    if (element === null) {
      return;
    }
    const watcher = new ResizeObserver(() => setView(element.clientHeight));
    watcher.observe(element);
    return () => watcher.disconnect();
  }, []);

  useEffect(() => {
    scroller.current?.scrollTo({ top: 0 });
    setTop(0);
    setResized({});
  }, [key]);

  const first = Math.max(0, Math.floor(top / ROW_HEIGHT) - OVERSCAN);
  const last = Math.min(height, Math.ceil((top + view) / ROW_HEIGHT) + OVERSCAN);

  useEffect(() => {
    onRange?.(first, last);
  }, [first, last, onRange]);

  const indices = Array.from({ length: Math.max(0, last - first) }, (_, offset) => first + offset);

  return (
    <div ref={scroller} className="grid-scroll" onScroll={(event) => setTop(event.currentTarget.scrollTop)} role="grid" aria-rowcount={height} aria-colcount={columns.length}>
      <div className="grid-head" style={{ width: total, height: HEADER_HEIGHT }} role="row">
        <span className="grid-gutter" style={{ width: GUTTER_WIDTH }} />
        {columns.map((column, index) => (
          <Heading
            key={column.name + index}
            column={column}
            index={index}
            width={widths[index] ?? MIN_COLUMN}
            icon={icons[column.kind] ?? ""}
            tip={column.name + " · " + (labels[column.type] ?? shortType(column.dtype))}
            actions={actions}
            onResize={(at, width) => setResized((current) => ({ ...current, [at]: Math.round(width) }))}
            onFit={(at) => setResized((current) => Object.fromEntries(Object.entries(current).filter(([name]) => Number(name) !== at)))}
          />
        ))}
      </div>
      <div className="grid-body" style={{ width: total, height: height * ROW_HEIGHT }}>
        {indices.map((index) => {
          const row = rowAt(index);
          return (
            <div key={index} className={index % 2 === 1 ? "grid-row odd" : "grid-row"} style={{ transform: "translateY(" + index * ROW_HEIGHT + "px)", height: ROW_HEIGHT, width: total }} role="row" aria-rowindex={index + 1}>
              <span className="grid-gutter" style={{ width: GUTTER_WIDTH }}>
                {index + 1}
              </span>
              {columns.map((column, position) => {
                const width = widths[position];
                if (row === undefined || row === null) {
                  return (
                    <span key={position} className="grid-cell pending" style={{ width }} role="gridcell">
                      <span className="skeleton" style={{ width: (SKELETON_WIDTHS[(index + position) % SKELETON_WIDTHS.length] ?? 0.5) * 100 + "%" } as CSSProperties} />
                    </span>
                  );
                }
                const value = row[position] ?? null;
                const classes = ["grid-cell"];
                if (value === null) classes.push("null");
                else if (column.numeric) classes.push("numeric");
                else if (column.nested !== null) classes.push("nested");
                return (
                  <span key={position} className={classes.join(" ")} style={{ width }} role="gridcell" title={cellTip(value, column)}>
                    {cellText(value, column)}
                  </span>
                );
              })}
            </div>
          );
        })}
      </div>
    </div>
  );
}
