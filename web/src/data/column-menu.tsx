/// docs/web/data/column-menu.md
import { useEffect, useMemo, useState } from "react";
import { Button } from "@uiwork/button/button";
import type { ColumnRequest } from "../column-actions";
import { Check } from "../editors/controls";
import { EDITOR_ICONS } from "../editors/icons";
import { item, MenuList, MenuPopover, SEPARATOR, submenu, type MenuEntry } from "../editors/menu";
import { Popover, type Spot } from "../editors/popover";
import { asText, ValueChecklist, type Value } from "../editors/value-list";
import { choosable, labelOf } from "../editors/value-row";
import type { Column, Condition, ConditionCatalog, Family, Registry } from "../protocol";
import { COPY_SUFFIX } from "../column-actions";
import { fieldReference } from "../formula";
import { LIST_TRANSFORMS, PARSE_JSON, TRANSFORMS, transformExpression, type Transform } from "../transforms";
import { useController } from "../store-react";
import { ArgumentDialog, FilterDialog } from "./dialogs";

const FILTER_MENUS: Readonly<Record<Family, string>> = {
  text: "Text Filters",
  number: "Number Filters",
  date: "Date Filters",
  "true/false": "Filters",
  other: "Filters",
};
const EXPLODE_LABEL = "Expand to new rows";
const MORE_TYPES = "More types";

export interface MenuTarget {
  node: string;
  port: string;
  column: Column;
  spot: Spot;
}

export interface MenuActions {
  request: (request: ColumnRequest) => void;
  rename: () => void;
  close: () => void;
}

function capitalised(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function typeEntries(registry: Registry, column: Column, choose: (type: string) => void): MenuEntry[] {
  const make = (name: string): MenuEntry =>
    item(registry.types.labels[name] ?? name, () => choose(name), registry.type_icons[registry.types.kinds[name] ?? "other"], { current: name === column.type, disabled: name === column.type });
  return [...registry.types.common.map(make), SEPARATOR, submenu(MORE_TYPES, registry.types.more.map(make))];
}

function listCondition(catalog: ConditionCatalog, field: string, checked: Value[], unchecked: Value[]): Condition {
  const shorter = unchecked.length < checked.length;
  return { ...catalog.blank, field, operator: shorter ? "not_one_of" : "one_of", values: shorter ? unchecked : checked };
}

type Dialog = { kind: "filter"; operator: string } | null;

export function useDistinct(target: MenuTarget | null): { values: Value[]; truncated: boolean; loading: boolean } {
  const controller = useController();
  const [state, setState] = useState<{ values: Value[]; truncated: boolean; loading: boolean }>({ values: [], truncated: false, loading: true });
  useEffect(() => {
    if (target === null) {
      return;
    }
    let live = true;
    const { doc } = controller.store.getState();
    void controller
      .host()
      .distinctValues({ workflow: doc.workflow, path: doc.path, node: target.node, port: target.port, column: target.column.name })
      .then((outcome) => {
        if (live) {
          setState(outcome.ok ? { values: outcome.values.map(asText), truncated: outcome.truncated, loading: false } : { values: [], truncated: false, loading: false });
        }
      });
    return () => {
      live = false;
    };
  }, [target?.node, target?.port, target?.column.name]);
  return state;
}

export function ColumnMenu({ target, actions }: { target: MenuTarget; actions: MenuActions }) {
  const registry = useController().store.getState().registry as Registry;
  const { column } = target;
  const distinct = useDistinct(target);
  const [shown, setShown] = useState(true);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [checked, setChecked] = useState<Set<Value> | null>(null);
  const values = distinct.values;
  const selected = checked ?? new Set(values);
  const catalog = registry.conditions;
  const field = column.name;

  const finish = (request: ColumnRequest) => {
    actions.request(request);
    actions.close();
  };
  const blankFilter = (operator: string): Condition => ({ ...catalog.blank, field, operator });

  const entries = useMemo<MenuEntry[]>(() => {
    const icon = EDITOR_ICONS;
    return [
      item("Sort Ascending", () => finish({ kind: "sort", field, descending: false }), icon.sortAscending),
      item("Sort Descending", () => finish({ kind: "sort", field, descending: true }), icon.sortDescending),
      SEPARATOR,
      item("Remove Empty", () => finish({ kind: "filter", conditions: [{ ...blankFilter(column.family === "text" ? "is_not_empty" : "is_not_null") }] })),
      submenu(
        FILTER_MENUS[column.family],
        choosable(catalog, column.family, false).map((operator) =>
          item(capitalised(labelOf(operator, column.family)) + "…", () => setDialog({ kind: "filter", operator: operator.key })),
        ),
      ),
    ];
  }, [column, registry]);

  const apply = () => {
    const unchecked = values.filter((value) => !selected.has(value));
    if (unchecked.length === 0) {
      actions.close();
      return;
    }
    finish({ kind: "filter", conditions: [listCondition(catalog, field, values.filter((value) => selected.has(value)), unchecked)] });
  };

  return (
    <>
      {shown ? (
        <Popover anchor={target.spot} label={"Filter " + field} role="presentation" className="column-menu" onClose={actions.close}>
          <MenuList entries={entries} label={"Sort and filter " + field} onDone={() => setShown(false)} />
          <ValueChecklist label="values" values={values} checked={selected} onChange={setChecked} truncated={distinct.truncated} loading={distinct.loading} onSubmit={apply} />
          <div className="popup-actions">
            <Button variant="primary" onClick={apply} disabled={distinct.loading}>
              OK
            </Button>
            <Button onClick={actions.close}>Cancel</Button>
          </div>
        </Popover>
      ) : null}
      {dialog?.kind === "filter" ? (
        <FilterDialog
          column={column}
          operator={dialog.operator}
          sample={values.filter((value): value is string => value !== null)}
          catalog={catalog}
          onClose={actions.close}
          onApply={(conditions) => finish({ kind: "filter", conditions })}
        />
      ) : null}
    </>
  );
}

export function ActionsMenu({ target, actions }: { target: MenuTarget; actions: MenuActions }) {
  const registry = useController().store.getState().registry as Registry;
  const { column } = target;
  const field = column.name;
  const [shown, setShown] = useState(true);
  const [asking, setAsking] = useState<Transform | null>(null);

  const finish = (request: ColumnRequest) => {
    actions.request(request);
    actions.close();
  };

  const entries = useMemo<MenuEntry[]>(() => {
    const icon = EDITOR_ICONS;
    const list: MenuEntry[] = [
      item("Remove", () => finish({ kind: "remove", field, others: false }), icon.removeColumn),
      item("Remove Other Columns", () => finish({ kind: "remove", field, others: true }), icon.keepColumn),
      item("Duplicate Column", () => finish({ kind: "formula", field, expression: fieldReference(field), type: "", output: field + COPY_SUFFIX }), icon.duplicate),
      SEPARATOR,
      item("Remove Duplicates", () => finish({ kind: "duplicates", field, keep: false }), icon.unique),
      item("Keep Duplicates", () => finish({ kind: "duplicates", field, keep: true }), icon.duplicates),
      SEPARATOR,
      submenu("Change Type", typeEntries(registry, column, (type) => finish({ kind: "type", field, type })), icon.changeType),
    ];
    const group = TRANSFORMS[column.group];
    if (group !== undefined) {
      const entriesOf = group.map((transform) =>
        item(transform.label, () => {
          if (transform.ask === "none") {
            finish({ kind: "formula", field, expression: transformExpression(transform, field) });
          } else {
            setAsking(transform);
          }
        }),
      );
      if (column.group === "Text") {
        entriesOf.push(SEPARATOR, item(PARSE_JSON, () => finish({ kind: "parse_json", field })));
      }
      list.push(submenu("Transform", entriesOf, icon.transform));
    }
    list.push(SEPARATOR);
    if (column.text_tools) {
      list.push(
        item("Replace Values…", () => finish({ kind: "replace", field }), icon.findReplace),
        submenu("Split Column", [item("By Delimiter…", () => finish({ kind: "split", field }))], icon.textToColumns),
      );
    }
    list.push(
      item("Group By…", () => finish({ kind: "group", field }), icon.groupBy),
      submenu(
        "Fill",
        [item("Down", () => finish({ kind: "fill", field, up: false }), icon.fillDown), item("Up", () => finish({ kind: "fill", field, up: true }), icon.fillUp)],
        icon.fillDown,
      ),
      SEPARATOR,
      item("Unpivot Other Columns", () => finish({ kind: "unpivot", field }), icon.unpivot),
      SEPARATOR,
      item("Rename…", () => {
        actions.rename();
        actions.close();
      }, icon.rename),
    );
    return list;
  }, [column, registry]);

  return (
    <>
      {shown ? (
        <Popover anchor={target.spot} label={"Column " + field} role="presentation" className="menu-popover" grab="none" onClose={actions.close}>
          <MenuList entries={entries} label={"Column " + field} onDone={() => setShown(false)} />
        </Popover>
      ) : null}
      {asking !== null ? (
        <ArgumentDialog transform={asking} onClose={actions.close} onDone={(argument) => finish({ kind: "formula", field, expression: transformExpression(asking, field, argument) })} />
      ) : null}
    </>
  );
}

export function TypeMenu({ target, actions }: { target: MenuTarget; actions: MenuActions }) {
  const registry = useController().store.getState().registry as Registry;
  const entries = useMemo(
    () => typeEntries(registry, target.column, (type) => {
      actions.request({ kind: "type", field: target.column.name, type });
    }),
    [registry, target.column],
  );
  return <MenuPopover anchor={target.spot} entries={entries} label={"Change type of " + target.column.name} onClose={actions.close} />;
}

export function ExpandMenu({ target, actions }: { target: MenuTarget; actions: MenuActions }) {
  const { column } = target;
  const keys = column.keys;
  const [checked, setChecked] = useState<Set<Value>>(() => new Set(keys));
  const [prefix, setPrefix] = useState(true);
  const chosen = keys.filter((key) => checked.has(key));
  const submit = () => {
    if (chosen.length > 0) {
      actions.request({ kind: "expand", field: column.name, keys: chosen.length === keys.length ? [] : chosen, prefix });
      actions.close();
    }
  };
  return (
    <Popover anchor={target.spot} label={"Expand " + column.name} className="expand-popup" onClose={actions.close}>
      <div className="popup-title" title={column.name}>
        {column.name}
      </div>
      <ValueChecklist label="fields" values={keys} checked={checked} onChange={setChecked} truncated={false} focusSearch onSubmit={submit} />
      <div className="popup-option">
        <Check checked={prefix} onChange={setPrefix}>
          Use original column name as prefix
        </Check>
      </div>
      <div className="popup-actions">
        <Button
          variant="primary"
          disabled={chosen.length === 0}
          onClick={submit}
        >
          OK
        </Button>
        <Button onClick={actions.close}>Cancel</Button>
      </div>
    </Popover>
  );
}

export function ListMenu({ target, actions }: { target: MenuTarget; actions: MenuActions }) {
  const field = target.column.name;
  const [shown, setShown] = useState(true);
  const [asking, setAsking] = useState<Transform | null>(null);
  const entries = useMemo<MenuEntry[]>(
    () => [
      item(EXPLODE_LABEL, () => {
        actions.request({ kind: "explode", field });
        actions.close();
      }),
      ...LIST_TRANSFORMS.map((transform) =>
        item(transform.label, () => {
          if (transform.ask === "none") {
            actions.request({ kind: "formula", field, expression: transformExpression(transform, field) });
            actions.close();
          } else {
            setAsking(transform);
          }
        }),
      ),
    ],
    [field],
  );
  return (
    <>
      {shown ? <Popover anchor={target.spot} label={"Expand " + field} role="presentation" className="menu-popover" grab="none" onClose={actions.close}><MenuList entries={entries} label={"Expand " + field} onDone={() => setShown(false)} /></Popover> : null}
      {asking !== null ? (
        <ArgumentDialog
          transform={asking}
          onClose={actions.close}
          onDone={(argument) => {
            actions.request({ kind: "formula", field, expression: transformExpression(asking, field, argument) });
            actions.close();
          }}
        />
      ) : null}
    </>
  );
}
