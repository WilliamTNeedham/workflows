/// docs/web/data/dialogs.md
import { useEffect, useRef, useState } from "react";
import { Button } from "@uiwork/button/button";
import { Dialog } from "@uiwork/dialog/dialog";
import { NumberInput, TextInput } from "../editors/controls";
import type { Column, Condition, ConditionCatalog } from "../protocol";
import { useController } from "../store-react";
import { ValueRow, type ValueFields } from "../editors/value-row";
import { DEFAULT_SEPARATOR, DIGITS_RANGE, argumentText, type Transform } from "../transforms";

export interface ArgumentDialogProps {
  transform: Transform;
  onDone: (argument: string) => void;
  onClose: () => void;
}

export function ArgumentDialog({ transform, onDone, onClose }: ArgumentDialogProps) {
  const [digits, setDigits] = useState(0);
  const [separator, setSeparator] = useState(DEFAULT_SEPARATOR);
  const title = transform.label.replace(/…$/, "");
  const submit = () => onDone(argumentText(transform, transform.ask === "digits" ? String(Math.min(DIGITS_RANGE[1], Math.max(DIGITS_RANGE[0], digits))) : separator));
  return (
    <Dialog
      open
      onClose={onClose}
      title={title}
      closeLabel="Close"
      actions={
        <>
          <Button variant="primary" type="submit" form="argument-form">
            OK
          </Button>
          <Button onClick={onClose}>Cancel</Button>
        </>
      }
    >
      <form
        id="argument-form"
        className="dialog-form"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        {transform.ask === "digits" ? (
          <>
            <span className="caption">Decimal places</span>
            <NumberInput integer label="Decimal places" value={digits} minimum={DIGITS_RANGE[0]} onChange={setDigits} />
          </>
        ) : (
          <>
            <span className="caption">Separator</span>
            <TextInput value={separator} aria-label="Separator" onChange={setSeparator} onFocus={(event) => event.currentTarget.select()} autoFocus />
          </>
        )}
      </form>
    </Dialog>
  );
}

export interface FilterDialogProps {
  column: Column;
  operator: string;
  sample: string[];
  catalog: ConditionCatalog;
  onApply: (conditions: Condition[]) => void;
  onClose: () => void;
}

const AND = "And";
const OR = "Or";

export function FilterDialog({ column, operator, sample, catalog, onApply, onClose }: FilterDialogProps) {
  const controller = useController();
  const [first, setFirst] = useState<ValueFields>({ operator, value: "", value2: "", values: [] });
  const [second, setSecond] = useState<ValueFields>({ operator: "", value: "", value2: "", values: [] });
  const [join, setJoin] = useState(AND);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    form.current?.querySelector<HTMLInputElement>("input[role='combobox']")?.focus();
  }, []);

  const conditions = (): Condition[] => {
    const rows: Condition[] = [{ ...catalog.blank, field: column.name, ...first, join: AND }];
    if (second.operator !== "") {
      rows.push({ ...catalog.blank, field: column.name, ...second, join });
    }
    return rows;
  };

  const confirm = async () => {
    const rows = conditions();
    setBusy(true);
    const reply = await controller.host().validateConditions({ conditions: rows, field: column.name, type: column.type });
    setBusy(false);
    if (!reply.ok) {
      setError(reply.problems[0]?.text ?? "The conditions could not be checked.");
    } else if (!reply.valid) {
      setError(reply.problem?.text ?? "The conditions are not valid.");
    } else {
      onApply(rows);
    }
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title="Filter rows"
      closeLabel="Close"
      actions={
        <>
          <Button variant="primary" type="submit" form="filter-form" disabled={busy}>
            OK
          </Button>
          <Button onClick={onClose}>Cancel</Button>
        </>
      }
    >
      <form
        id="filter-form"
        ref={form}
        className="dialog-form"
        onSubmit={(event) => {
          event.preventDefault();
          void confirm();
        }}
      >
        <p className="dialog-intro">{"Keep rows where '" + column.name + "'"}</p>
        <ValueRow fields={first} kind={column.family} catalog={catalog} lists={false} suggestions={sample} label="First condition" onChange={(patch) => setFirst({ ...first, ...patch })} />
        <div className="dialog-join" role="radiogroup" aria-label="Combine the conditions with">
          {[AND, OR].map((choice) => (
            <label key={choice}>
              <input type="radio" name="join" checked={join === choice} onChange={() => setJoin(choice)} />
              {choice}
            </label>
          ))}
        </div>
        <ValueRow fields={second} kind={column.family} catalog={catalog} lists={false} optional suggestions={sample} label="Second condition" onChange={(patch) => setSecond({ ...second, ...patch })} />
        {error !== "" ? (
          <p className="dialog-error" role="alert">
            {error}
          </p>
        ) : null}
      </form>
    </Dialog>
  );
}
