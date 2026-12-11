# Bridge types (`web/src/protocol.ts`)

The TypeScript twin of [../webui/bridge.md](../webui/bridge.md): one interface per JSON shape, and `PROTOCOL`, which must equal the host's (checked by `checkProtocol` in [bridge.md](bridge.md)). Change them together.

- `Problem`, `Failure`, `Reply<T>` (`{ok: true} & T` or `Failure`).
- The registry: `Tool` (with `dynamic`), `Port`, `Setting` (all fields, including `also_when`, `suggest` and `secret`), `SettingKind`, `FormulaFunction`, `TypeCatalog`, `Registry`; `Hello`.
- The document: `Workflow`, `NodeRecord`, `ConnectionRecord`, `Fragment`.
- Files: `Opened`, `Saved`, `Exported` (`cancelled`, `path`: the reply of `export_fabric`), `SaveChoice`, `Picked`, `Preferences`, `ExpressionCheck`.
- Conditions: `Family`, `Arity`, `Operator`, `Condition` and `ConditionCatalog` (the registry's `conditions`); `TypeCatalog.kinds` maps a type name to its icon kind.
- Data: `Frame`, `Column` (with `family`, `type`, `group`, `text_tools`, `keys`), `TypeKind`, `NestedKind`, `Cell` (JSON), `SchemaColumn`.
- Log: `LogLevel`, `LogFailure` (`kind`, `text`, `trace`), `LogRecord` (one record, as in [../webui/bridge.md](../webui/bridge.md#log)) and `LogHistory` (`records`). `PROTOCOL` is 3.
- Jobs: `Started`, `PreviewResult`, `SchemasResult`, `DistinctResult`, `ToolStateResult` (`tool`, `values`, `choices`), `RunResult` (with `NodeRun`), `JobResult`, `JobFailure`, `JobOutcome`, and the requests `PreviewRequest` and `RunRequest`. Each job result has a `kind` that tells the union apart.
