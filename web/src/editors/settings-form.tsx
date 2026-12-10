/// docs/web/editors/settings-form.md
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { asText, type Value } from "./value-list";
import type { NodeRecord, SchemaColumn, Setting, Tool, ToolStateResult } from "../protocol";
import { resolvedConfig, visible } from "../node-config";
import { useAppState, useController } from "../store-react";
import { Caption } from "./controls";
import { EditorContext, type DistinctValues, type EditorApi } from "./context";
import { SettingEditor } from "./setting-editor";
import "./editors.css";

const SCHEMA_DELAY = 350;
const STATE_DELAY = 250;
const NO_CHOICES: string[] = [];

type ToolState = Pick<ToolStateResult, "values" | "choices">;
const NO_VALUES: DistinctValues = { values: [], truncated: false };

type Schemas = Record<string, SchemaColumn[][]>;

function useInputSchemas(node: NodeRecord, tool: Tool): { schemas: Schemas; loaded: boolean } {
  const controller = useController();
  const workflow = useAppState((state) => state.doc.workflow);
  const path = useAppState((state) => state.doc.path);
  const [found, setFound] = useState<{ node: string; key: string; schemas: Schemas } | null>(null);
  const key = useMemo(
    () =>
      JSON.stringify([
        path,
        workflow.connections,
        workflow.nodes.filter((other) => other.id !== node.id).map((other) => [other.id, other.tool, other.config]),
      ]),
    [workflow, path, node.id],
  );
  const sequence = useRef(0);
  const wanted = tool.inputs.length > 0;
  useEffect(() => {
    if (!wanted) {
      return;
    }
    sequence.current += 1;
    const mine = sequence.current;
    const timer = window.setTimeout(
      () => {
        const { doc } = controller.store.getState();
        void controller
          .host()
          .inputSchemas({ workflow: doc.workflow, path: doc.path, node: node.id })
          .then((outcome) => {
            if (mine === sequence.current) {
              setFound({ node: node.id, key, schemas: outcome.ok ? outcome.schemas : {} });
            }
          });
      },
      found !== null && found.node === node.id ? SCHEMA_DELAY : 0,
    );
    return () => window.clearTimeout(timer);
  }, [key, node.id, wanted]);
  if (!wanted) {
    return { schemas: {}, loaded: true };
  }
  return found !== null && found.node === node.id ? { schemas: found.schemas, loaded: true } : { schemas: {}, loaded: false };
}

function useToolState(node: NodeRecord, tool: Tool, config: Record<string, unknown>): ToolState | null {
  const controller = useController();
  const path = useAppState((state) => state.doc.path);
  const [found, setFound] = useState<{ node: string; state: ToolState } | null>(null);
  const key = useMemo(() => JSON.stringify([path, config]), [path, config]);
  const sequence = useRef(0);
  useEffect(() => {
    if (!tool.dynamic) {
      return;
    }
    sequence.current += 1;
    const mine = sequence.current;
    const timer = window.setTimeout(
      () => {
        void controller
          .host()
          .toolState({ tool: tool.key, config, path })
          .then((outcome) => {
            if (mine === sequence.current && outcome.ok) {
              setFound({ node: node.id, state: { values: outcome.values, choices: outcome.choices } });
            }
          });
      },
      found !== null && found.node === node.id ? STATE_DELAY : 0,
    );
    return () => window.clearTimeout(timer);
  }, [key, node.id, tool]);
  return tool.dynamic && found !== null && found.node === node.id ? found.state : null;
}

function merged(schemas: Schemas, port: string): Map<string, SchemaColumn> {
  const lists = port !== "" ? schemas[port] : Object.values(schemas)[0];
  const columns = new Map<string, SchemaColumn>();
  for (const schema of lists ?? []) {
    for (const column of schema) {
      if (!columns.has(column.name)) {
        columns.set(column.name, column);
      }
    }
  }
  return columns;
}

export function SettingsForm({ node, tool }: { node: NodeRecord; tool: Tool }) {
  const controller = useController();
  const registry = useAppState((state) => state.registry);
  const { schemas, loaded } = useInputSchemas(node, tool);
  const config = useMemo(() => resolvedConfig(node, tool), [node, tool]);
  const state = useToolState(node, tool, config);
  const derived = useMemo(() => (state === null ? config : { ...config, ...state.values }), [config, state]);
  const nodeId = node.id;

  const set = useCallback((key: string, value: unknown) => controller.editNode(nodeId, { config: { [key]: value } }), [controller, nodeId]);
  const columnsFor = useCallback((port: string) => [...merged(schemas, port).keys()], [schemas]);
  const schemaFor = useCallback((port: string) => merged(schemas, port), [schemas]);
  const values = useCallback(
    async (port: string, column: string): Promise<DistinctValues> => {
      const { doc } = controller.store.getState();
      const source = doc.workflow.connections.find((connection) => connection.to === nodeId && connection.to_port === port);
      if (source === undefined) {
        return NO_VALUES;
      }
      const outcome = await controller.host().distinctValues({ workflow: doc.workflow, path: doc.path, node: source.from, port: source.from_port, column });
      if (!outcome.ok) {
        return NO_VALUES;
      }
      return { values: outcome.values.map((cell): Value => asText(cell)), truncated: outcome.truncated };
    },
    [controller, nodeId],
  );
  const validate = useCallback(
    async (expression: string, columns: string[], rowReferences: boolean) => {
      const reply = await controller.host().validateExpression({ expression, columns: columns.length > 0 ? columns : null, row_references: rowReferences });
      return reply.ok ? reply : null;
    },
    [controller],
  );
  const pick = useCallback(
    async (setting: Setting, current: string): Promise<string | null> => {
      const { doc } = controller.store.getState();
      const reply = await controller.host().pickFile({
        kind: setting.kind === "file_save" ? "save" : "open",
        title: setting.label,
        filter: setting.file_filter,
        current,
        path: doc.path,
      });
      if (!reply.ok) {
        controller.notify("danger", reply.problems[0]?.text ?? "The file could not be chosen.");
        return null;
      }
      return reply.cancelled || reply.path === undefined ? null : reply.path;
    },
    [controller],
  );

  if (registry === null) {
    return null;
  }
  const api: EditorApi = {
    node,
    tool,
    config,
    loaded,
    types: registry.types,
    conditions: registry.conditions,
    functions: registry.functions,
    set,
    columnsFor,
    schemaFor,
    values,
    validate,
    pick,
    suggestions: (key: string) => state?.choices[key] ?? NO_CHOICES,
  };
  const shown = tool.settings.filter((setting) => visible(setting, derived));
  const detached = loaded && tool.inputs.length > 0 && Object.keys(schemas).length === 0;
  return (
    <EditorContext.Provider value={api}>
      {detached ? <p className="setting-note">Connect an input to choose fields from a list.</p> : null}
      {shown.length === 0 ? <p className="setting-note">This tool has no settings.</p> : null}
      {shown.map((setting) => (
        <section key={setting.key} className={"setting setting-" + setting.kind}>
          {setting.kind === "boolean" ? null : <Caption>{setting.label}</Caption>}
          <SettingEditor setting={setting} />
        </section>
      ))}
    </EditorContext.Provider>
  );
}
