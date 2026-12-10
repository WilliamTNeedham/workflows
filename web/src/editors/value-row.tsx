/// docs/web/editors/value-row.md
import { useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { Button } from "@uiwork/button/button";
import type { Condition, ConditionCatalog, Family, Operator } from "../protocol";
import { Icon } from "./controls";
import type { DistinctValues } from "./context";
import { Popover } from "./popover";
import { ComboBox, Select, type Option } from "./select";
import { displayValue, ValueChecklist, type Value } from "./value-list";

export const NO_OPERATOR = "";
const SUMMARY_LIMIT = 3;
const IN_LAST_DAYS = "in_last_days";

const PLACEHOLDERS: Readonly<Record<Family, string>> = {
  text: "Enter text",
  number: "Enter a number",
  date: "YYYY-MM-DD",
  "true/false": "true or false",
  other: "Enter a value",
};

export function labelOf(operator: Operator, kind: Family): string {
  return kind === "date" && operator.date_label !== "" ? operator.date_label : operator.label;
}

export function choosable(catalog: ConditionCatalog, kind: Family, lists: boolean): Operator[] {
  return catalog.operators.filter((operator) => operator.families.includes(kind) && (lists || operator.arity !== "list"));
}

export function summary(values: Value[]): string {
  if (values.length === 0) {
    return "Choose values…";
  }
  const shown = values.slice(0, SUMMARY_LIMIT).map(displayValue).join(", ");
  const extra = values.length - SUMMARY_LIMIT;
  return extra > 0 ? shown + " +" + extra : shown;
}

export type ValueFields = Pick<Condition, "operator" | "value" | "value2" | "values">;

interface ValuePopupProps {
  anchor: RefObject<HTMLElement | null>;
  chosen: Value[];
  load: () => Promise<DistinctValues>;
  onDone: (values: Value[]) => void;
  onClose: () => void;
}

function ValuePopup({ anchor, chosen, load, onDone, onClose }: ValuePopupProps) {
  const [loaded, setLoaded] = useState<DistinctValues | null>(null);
  const [checked, setChecked] = useState<Set<Value>>(() => new Set(chosen));
  useEffect(() => {
    let live = true;
    void load().then((result) => {
      if (live) setLoaded(result);
    });
    return () => {
      live = false;
    };
  }, []);
  const values = useMemo(() => {
    const present = loaded?.values ?? [];
    const extra = chosen.filter((value) => !present.includes(value));
    return [...extra, ...present];
  }, [loaded, chosen]);
  return (
    <Popover anchor={anchor} label="Choose values" className="value-popup" onClose={onClose}>
      <ValueChecklist label="values" values={values} checked={checked} onChange={setChecked} truncated={loaded?.truncated ?? false} loading={loaded === null} focusSearch onSubmit={() => onDone(values.filter((value) => checked.has(value)))} />
      <div className="popup-actions">
        <Button variant="primary" onClick={() => onDone(values.filter((value) => checked.has(value)))}>
          OK
        </Button>
        <Button onClick={onClose}>Cancel</Button>
      </div>
    </Popover>
  );
}

export interface ValueRowProps {
  fields: ValueFields;
  kind: Family;
  onChange: (patch: Partial<ValueFields>) => void;
  catalog: ConditionCatalog;
  load?: () => Promise<DistinctValues>;
  suggestions?: string[];
  optional?: boolean;
  lists?: boolean;
  label: string;
}

export function ValueRow({ fields, kind, onChange, catalog, load, suggestions = [], optional = false, lists = true, label }: ValueRowProps) {
  const operators = useMemo(() => choosable(catalog, kind, lists), [catalog, kind, lists]);
  const operator = catalog.operators.find((candidate) => candidate.key === fields.operator);
  const fits = operator !== undefined && operator.families.includes(kind) && (lists || operator.arity !== "list");
  const fallback = optional ? NO_OPERATOR : (catalog.defaults[kind] ?? catalog.defaults.other);
  const picker = useRef<HTMLButtonElement>(null);
  const [choosing, setChoosing] = useState(false);

  useEffect(() => {
    if (!fits && !(optional && fields.operator === NO_OPERATOR)) {
      onChange({ operator: fallback });
    }
  }, [fits, kind]);

  const options = useMemo<Option[]>(() => {
    const listed = operators.map((candidate) => ({ value: candidate.key, label: labelOf(candidate, kind) }));
    return optional ? [{ value: NO_OPERATOR, label: "None" }, ...listed] : listed;
  }, [operators, optional, kind]);

  const chosen = operator !== undefined && fits ? operator : undefined;
  const hint = chosen?.key === IN_LAST_DAYS ? "Number of days" : PLACEHOLDERS[chosen?.value_family ?? kind];

  return (
    <div className="value-row-editor">
      <Select value={fits ? fields.operator : optional ? NO_OPERATOR : fallback} options={options} label={label + " operator"} onChange={(next) => onChange({ operator: next })} />
      {chosen !== undefined && chosen.arity === "list" ? (
        <>
          <button ref={picker} type="button" className="select value-button" aria-label={label + " values"} onClick={() => setChoosing(!choosing)} disabled={load === undefined}>
            <span className={fields.values.length === 0 ? "select-value placeholder" : "select-value"}>{summary(fields.values)}</span>
            <Icon name="chevronDown" className="select-arrow" />
          </button>
          {choosing && load !== undefined ? (
            <ValuePopup
              anchor={picker}
              chosen={fields.values}
              load={load}
              onClose={() => setChoosing(false)}
              onDone={(values) => {
                setChoosing(false);
                onChange({ values });
              }}
            />
          ) : null}
        </>
      ) : null}
      {chosen !== undefined && (chosen.arity === "one" || chosen.arity === "two") ? (
        <div className="value-pair">
          <ComboBox value={fields.value} suggestions={suggestions} placeholder={hint} label={label + " value"} onChange={(next) => onChange({ value: next })} />
          {chosen.arity === "two" ? (
            <>
              <span className="value-and">and</span>
              <ComboBox value={fields.value2} suggestions={suggestions} placeholder={hint} label={label + " second value"} onChange={(next) => onChange({ value2: next })} />
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
