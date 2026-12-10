/// docs/web/editors/setting-editor.md
import { useMemo, useState } from "react";
import type { Setting } from "../protocol";
import { textOf } from "../node-config";
import { Check, Icon, NumberInput, TextInput } from "./controls";
import { useEditor } from "./context";
import { ConditionsEditor } from "./conditions-editor";
import { ExpressionEditor } from "./expression-editor";
import { ComboBox, Select } from "./select";
import { choiceOptions, TableEditor } from "./table-editor";

function ColumnsEditor({ setting }: { setting: Setting }) {
  const { config, set, columnsFor } = useEditor();
  const selected = Array.isArray(config[setting.key]) ? (config[setting.key] as string[]) : [];
  const [needle, setNeedle] = useState("");
  const names = useMemo(() => {
    const listed = columnsFor(setting.port);
    return [...listed, ...selected.filter((name) => !listed.includes(name))];
  }, [columnsFor, setting.port, selected]);
  const shown = names.filter((name) => needle.trim() === "" || name.toLowerCase().includes(needle.trim().toLowerCase()));
  const toggle = (name: string, on: boolean) => set(setting.key, names.filter((candidate) => (candidate === name ? on : selected.includes(candidate))));
  if (names.length === 0) {
    return <div className="setting-note">No fields to choose from yet.</div>;
  }
  return (
    <div className="checklist">
      {names.length > 6 ? (
        <div className="checklist-search">
          <Icon name="search" />
          <input type="text" aria-label={"Search " + setting.label} placeholder="Search fields" spellCheck={false} value={needle} onChange={(event) => setNeedle(event.target.value)} />
        </div>
      ) : null}
      <div className="checklist-actions">
        <button type="button" className="link-button" onClick={() => set(setting.key, names)}>
          All
        </button>
        <button type="button" className="link-button" onClick={() => set(setting.key, [])}>
          None
        </button>
        <span className="checklist-count">{selected.length + " of " + names.length}</span>
      </div>
      <div className="checklist-rows" role="group" aria-label={setting.label}>
        {shown.map((name) => (
          <Check key={name} className="value-row" checked={selected.includes(name)} onChange={(on) => toggle(name, on)}>
            {name}
          </Check>
        ))}
        {shown.length === 0 ? <div className="value-note">Nothing matches.</div> : null}
      </div>
    </div>
  );
}

function FileEditor({ setting, save }: { setting: Setting; save: boolean }) {
  const { config, set, pick } = useEditor();
  const value = textOf(config[setting.key]);
  return (
    <div className="file-field">
      <TextInput className="grow" value={value} placeholder="Choose a file" aria-label={setting.label} onChange={(next) => set(setting.key, next)} />
      <button
        type="button"
        className="chip strong"
        onClick={() =>
          void pick(setting, value).then((path) => {
            if (path !== null) set(setting.key, path);
          })
        }
      >
        <Icon name="open" />
        {save ? "Save to…" : "Browse…"}
      </button>
    </div>
  );
}

export function SettingEditor({ setting }: { setting: Setting }) {
  const { config, set, columnsFor, suggestions } = useEditor();
  const value = config[setting.key];
  const store = (next: unknown) => set(setting.key, next);
  switch (setting.kind) {
    case "multiline":
      return <textarea className="field-input code-area" aria-label={setting.label} spellCheck={false} rows={7} value={textOf(value)} onChange={(event) => store(event.target.value)} />;
    case "integer":
      return <NumberInput integer minimum={setting.minimum} label={setting.label} value={Number(value ?? 0)} onChange={store} />;
    case "number":
      return <NumberInput integer={false} label={setting.label} value={Number(value ?? 0)} onChange={store} />;
    case "boolean":
      return (
        <Check checked={Boolean(value)} onChange={store}>
          {setting.label}
        </Check>
      );
    case "choice":
      return <Select value={textOf(value)} options={choiceOptions(setting, textOf(value))} label={setting.label} onChange={store} />;
    case "file_open":
    case "file_save":
      return <FileEditor setting={setting} save={setting.kind === "file_save"} />;
    case "column":
      return <ComboBox value={textOf(value)} suggestions={columnsFor(setting.port)} label={setting.label} placeholder="Choose a field" onChange={store} />;
    case "columns":
      return <ColumnsEditor setting={setting} />;
    case "expression":
      return <ExpressionEditorSetting setting={setting} />;
    case "table":
      return <TableEditor setting={setting} />;
    case "conditions":
      return <ConditionsEditor setting={setting} />;
    default:
      if (setting.secret) {
        return <TextInput type="password" value={textOf(value)} aria-label={setting.label} onChange={store} />;
      }
      if (setting.suggest) {
        return <ComboBox value={textOf(value)} suggestions={suggestions(setting.key)} label={setting.label} placeholder="" onChange={store} />;
      }
      return <TextInput value={textOf(value)} aria-label={setting.label} onChange={store} />;
  }
}

function ExpressionEditorSetting({ setting }: { setting: Setting }) {
  const { config, set, columnsFor } = useEditor();
  return (
    <ExpressionEditor
      label={setting.label}
      value={textOf(config[setting.key])}
      columns={[...columnsFor(setting.port), ...setting.extra_fields]}
      rowReferences={setting.row_references}
      onChange={(next) => set(setting.key, next)}
    />
  );
}
