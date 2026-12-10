/// docs/web/editors/context.md
import { createContext, useContext } from "react";
import type { ConditionCatalog, ExpressionCheck, FormulaFunction, NodeRecord, SchemaColumn, Setting, Tool, TypeCatalog } from "../protocol";
import type { Row } from "../node-config";
import type { Value } from "./value-list";

export interface DistinctValues {
  values: Value[];
  truncated: boolean;
}

export interface EditorApi {
  node: NodeRecord;
  tool: Tool;
  config: Row;
  loaded: boolean;
  types: TypeCatalog;
  conditions: ConditionCatalog;
  functions: FormulaFunction[];
  set: (key: string, value: unknown) => void;
  columnsFor: (port: string) => string[];
  schemaFor: (port: string) => Map<string, SchemaColumn>;
  values: (port: string, column: string) => Promise<DistinctValues>;
  validate: (expression: string, columns: string[], rowReferences: boolean) => Promise<ExpressionCheck | null>;
  pick: (setting: Setting, current: string) => Promise<string | null>;
  suggestions: (key: string) => string[];
}

export const EditorContext = createContext<EditorApi | null>(null);

export function useEditor(): EditorApi {
  const api = useContext(EditorContext);
  if (api === null) {
    throw new Error("useEditor needs a settings form");
  }
  return api;
}
