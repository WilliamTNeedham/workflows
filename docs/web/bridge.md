# The bridge client (`web/src/bridge.ts`)

A typed, promise-based wrapper over the `QWebChannel` object `workflow` ([contract](../webui/bridge.md)).

- `Bridge.connect()`: waits for `window.QWebChannel` (injected by the host) and `qt.webChannelTransport`, and resolves with the bridge. Without them (a plain browser) it rejects with a `no_host` problem saying the page must be opened by Workflow.
- **One method per slot**, named in camelCase (`openWorkflow`, `saveWorkflowAs`, `resultRows`, …). Each sends its request as JSON text and parses the reply, so every method returns `Reply<…>`: check `ok` before using the payload.
- **Jobs** (`preview`, `inputSchemas`, `distinctValues`, `toolState`, `run`): start the job, then resolve with the `job_finished` result for that ticket. Results that arrive before the ticket reply are kept in `early`, because the signal can overtake the reply. A failed start resolves as a failed outcome, so callers have one path. Jobs cannot be cancelled; callers ignore stale results (see the sequence guard in [controller.md](controller.md)).
- `validateConditions({conditions, field, type})`: the Filter dialog's check, `{valid, problem}`.
- `onCloseRequested(listener)`: the host's `close_requested` signal.
- `onLog(listener)`: each `log_record` signal, parsed as a `LogRecord`. `logHistory()`: the host's `log_history` slot, `{records}`.
- `checkProtocol(hello)`: a `protocol_mismatch` problem when the host's version differs, else `null`.
- `problemOf(code, text)` and `failureOf(code, text)`: make a client-side problem in the same shape as the host's.
