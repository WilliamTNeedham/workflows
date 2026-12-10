/// docs/web/editors/table-editor.md
import { useEffect, useState, type CSSProperties } from "react";
import type { Setting } from "../protocol";
import { blankRow, rowsOf, textOf, type Row } from "../node-config";
import { Check, Icon, NumberInput, TextInput } from "./controls";
import { useEditor } from "./context";
import { ExpressionEditor } from "./expression-editor";
import { ComboBox, Select, type Option } from "./select";

const FLAG_WIDTH = "3.25rem";
const CHOICE_WEIGHT = "1.4fr";
const EXPRESSION_WEIGHT = "1.6fr";

export function choiceOptions(setting: Setting, current: string): Option[] {
  const options = setting.choices.map((choice) => ({ value: choice, label: setting.labels?.[choice] ?? choice }));
  return current !== "" && !setting.choices.includes(current) ? [{ value: current, label: current }, ...options] : options;
}

function widthOf(column: Setting): string {
  if (column.kind === "boolean") return FLAG_WIDTH;
  if (column.kind === "choice") return CHOICE_WEIGHT;
  if (column.kind === "expression") return EXPRESSION_WEIGHT;
  return "1fr";
}

interface CellProps {
  column: Setting;
  row: Row;
  index: number;
  onPatch: (patch: Row) => void;
  onFocusRow: () => void;
}

function Cell({ column, row, index, onPatch, onFocusRow }: CellProps) {
  const { columnsFor } = useEditor();
  const value = row[column.key] ?? column.initial;
  const label = column.label + " of row " + (index + 1);
  const patch = (next: unknown) => onPatch({ [column.key]: next });
  switch (column.kind) {
    case "column":
      return <ComboBox value={textOf(value)} suggestions={columnsFor(column.port)} label={label} onChange={patch} />;
    case "choice":
      return <Select value={textOf(value)} options={choiceOptions(column, textOf(value))} label={label} onChange={patch} />;
    case "boolean":
      return <Check checked={Boolean(value)} label={label} onChange={patch} className="table-check" />;
    case "integer":
      return <NumberInput value={Number(value ?? 0)} integer minimum={column.minimum} label={label} onChange={patch} />;
    case "expression":
      return (
        <button type="button" className="expression-cell" aria-label={label} title={textOf(value)} onClick={onFocusRow}>
          {textOf(value) === "" ? <span className="placeholder">Formula</span> : textOf(value)}
        </button>
      );
    default:
      return <TextInput value={textOf(value)} aria-label={label} onChange={patch} />;
  }
}

export function TableEditor({ setting }: { setting: Setting }) {
  const { config, set, columnsFor } = useEditor();
  const rows = rowsOf(config[setting.key]);
  const [selected, setSelected] = useState(rows.length > 0 ? 0 : -1);
  const expression = setting.columns.findIndex((column) => column.kind === "expression");
  const expressionColumn = expression >= 0 ? setting.columns[expression] : undefined;
  const first = setting.columns[0];
  const everyField = first !== undefined && first.kind === "column" && expression < 0;

  useEffect(() => {
    setSelected((current) => (rows.length === 0 ? -1 : Math.min(Math.max(current, 0), rows.length - 1)));
  }, [rows.length]);

  const commit = (next: Row[], select: number) => {
    set(setting.key, next);
    setSelected(select);
  };
  const patchRow = (index: number, patch: Row) => commit(rows.map((row, position) => (position === index ? { ...row, ...patch } : row)), index);
  const add = () => commit([...rows, blankRow(setting.columns)], rows.length);
  const remove = () => {
    if (selected < 0 || selected >= rows.length) return;
    const rest = rows.filter((_, position) => position !== selected);
    commit(rest, Math.min(selected, rest.length - 1));
  };
  const move = (step: number) => {
    const target = selected + step;
    if (selected < 0 || target < 0 || target >= rows.length) return;
    const next = [...rows];
    const [taken] = next.splice(selected, 1);
    if (taken !== undefined) next.splice(target, 0, taken);
    commit(next, target);
  };
  const addAll = () => {
    if (first === undefined) return;
    const present = new Set(rows.map((row) => row[first.key]));
    const added = columnsFor(first.port)
      .filter((name) => !present.has(name))
      .map((name) => ({ ...blankRow(setting.columns), [first.key]: name }));
    commit([...rows, ...added], rows.length > 0 ? selected : added.length > 0 ? 0 : -1);
  };

  const template: CSSProperties = { "--columns": setting.columns.map(widthOf).join(" ") } as CSSProperties;
  const bound = expressionColumn !== undefined && selected >= 0 ? rows[selected] : undefined;
  const base = expressionColumn !== undefined ? columnsFor(expressionColumn.port) : [];
  const earlier =
    first === undefined ? [] : rows.slice(0, Math.max(selected, 0)).map((row) => textOf(row[first.key])).filter((name) => name !== "" && !base.includes(name));

  return (
    <div className="table-editor" style={template}>
      <div className="table-toolbar">
        <button type="button" className="chip" onClick={add}>
          <Icon name="add" />
          Add
        </button>
        <button type="button" className="chip" onClick={remove} disabled={selected < 0}>
          Remove
        </button>
        <button type="button" className="chip" onClick={() => move(-1)} disabled={selected <= 0} aria-label="Move up">
          <Icon name="chevronDown" className="up" />
          Up
        </button>
        <button type="button" className="chip" onClick={() => move(1)} disabled={selected < 0 || selected >= rows.length - 1} aria-label="Move down">
          <Icon name="chevronDown" />
          Down
        </button>
        {everyField ? (
          <button type="button" className="chip" onClick={addAll}>
            Add all fields
          </button>
        ) : null}
      </div>
      <div className="table-grid" role="table" aria-label={setting.label}>
        <div className="table-head" role="row">
          <span className="table-index" />
          {setting.columns.map((column) => (
            <span key={column.key} role="columnheader" className={column.kind === "boolean" ? "flag" : undefined}>
              {column.label}
            </span>
          ))}
        </div>
        {rows.length === 0 ? <div className="table-empty">No rows yet. Use Add to create one.</div> : null}
        {rows.map((row, index) => (
          <div
            key={index}
            role="row"
            aria-selected={index === selected}
            className={index === selected ? "table-row selected" : "table-row"}
            onFocusCapture={() => setSelected(index)}
            onPointerDownCapture={() => setSelected(index)}
          >
            <button type="button" className="table-index" aria-label={"Select row " + (index + 1)} onClick={() => setSelected(index)}>
              {index + 1}
            </button>
            {setting.columns.map((column) => (
              <div key={column.key} role="cell" className={column.kind === "boolean" ? "tcell flag" : column.kind === "expression" ? "tcell wide" : "tcell"} data-label={column.label}>
                <Cell column={column} row={row} index={index} onPatch={(patch) => patchRow(index, patch)} onFocusRow={() => setSelected(index)} />
              </div>
            ))}
          </div>
        ))}
      </div>
      {expressionColumn !== undefined && bound !== undefined ? (
        <div className="table-expression">
          <span className="caption">{expressionColumn.label + " of row " + (selected + 1)}</span>
          <ExpressionEditor
            label={expressionColumn.label}
            value={textOf(bound[expressionColumn.key])}
            columns={[...base, ...earlier]}
            rowReferences={false}
            onChange={(value) => patchRow(selected, { [expressionColumn.key]: value })}
          />
        </div>
      ) : null}
    </div>
  );
}
