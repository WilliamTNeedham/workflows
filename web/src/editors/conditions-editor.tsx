/// docs/web/editors/conditions-editor.md
import type { Condition, Family, Setting } from "../protocol";
import { rowsOf, textOf } from "../node-config";
import { Icon, IconButton } from "./controls";
import { useEditor } from "./context";
import { ComboBox, Select, type Option } from "./select";
import { ValueRow, type ValueFields } from "./value-row";

const CHOOSE = "Choose a field…";

interface CardProps {
  index: number;
  row: Condition;
  port: string;
  onPatch: (patch: Partial<Condition>) => void;
  onRemove: () => void;
}

function Card({ index, row, port, onPatch, onRemove }: CardProps) {
  const { conditions, columnsFor, schemaFor, values } = useEditor();
  const names = columnsFor(port);
  const schema = schemaFor(port);
  const hasSchema = names.length > 0;
  const field = textOf(row.field);
  const kind: Family = schema.get(field)?.family ?? "other";
  const options: Option[] = (field !== "" && !names.includes(field) ? [field, ...names] : names).map((name) => ({ value: name, label: name }));
  const joins: Option[] = conditions.joins.map((join) => ({ value: join, label: join }));
  return (
    <div className="condition-card">
      <div className="condition-top">
        {index === 0 ? (
          <span className="condition-lead">Where</span>
        ) : (
          <Select className="join-select" value={row.join} options={joins} label="Join with the previous condition" onChange={(join) => onPatch({ join })} />
        )}
        {hasSchema ? (
          <Select className="grow" value={field} options={options} label="Field" placeholder={CHOOSE} onChange={(next) => onPatch({ field: next, values: [] })} />
        ) : (
          <ComboBox className="grow" value={field} suggestions={[]} label="Field" placeholder="Field name" onChange={(next) => onPatch({ field: next })} />
        )}
        <IconButton icon="dismiss" label="Remove condition" onClick={onRemove} />
      </div>
      {field !== "" || !hasSchema ? (
        <ValueRow
          fields={row as ValueFields}
          kind={kind}
          catalog={conditions}
          label="Condition"
          onChange={(patch) => onPatch(patch)}
          load={() => values(port, field)}
        />
      ) : null}
    </div>
  );
}

export function ConditionsEditor({ setting }: { setting: Setting }) {
  const { config, set, conditions } = useEditor();
  const stored = rowsOf(config[setting.key]) as unknown as Condition[];
  const rows = stored.length > 0 ? stored : [conditions.blank];
  const commit = (next: Condition[]) => set(setting.key, next);
  return (
    <div className="conditions">
      {rows.map((row, index) => (
        <Card
          key={index}
          index={index}
          row={row}
          port={setting.port}
          onPatch={(patch) => commit(rows.map((candidate, position) => (position === index ? { ...candidate, ...patch } : candidate)))}
          onRemove={() => {
            const rest = rows.filter((_, position) => position !== index);
            commit(rest.length > 0 ? rest : [conditions.blank]);
          }}
        />
      ))}
      <button type="button" className="link-button" onClick={() => commit([...rows, conditions.blank])}>
        <Icon name="add" />
        Add condition
      </button>
    </div>
  );
}
