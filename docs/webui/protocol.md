# The JSON envelope (`webui/protocol.py`)

The small vocabulary every slot uses; the shapes it produces are listed in [bridge.md](bridge.md).

- **`PROTOCOL`**: the contract version, reported by `hello`. It is 3 (the `log_record` signal and `log_history` slot). `APP_NAME`, `WORKFLOW_FILTER` (the `.flow` file filter), `NOTEBOOK_FILTER` (the `.ipynb` filter Export to Fabric saves with) and `CLIPBOARD_MIME` (`application/x-workflow-fragment`) are the other constants.
- **`Request`**: a frozen wrapper around the decoded JSON object, with typed readers. Each raises `EngineError("bad_request", text=…)` for a wrong type, so a bad request becomes a problem, not a crash.
  - `text(key, default)`: text or `None`.
  - `required(key)`: non-empty text.
  - `number(key, default)`: an integer (booleans are refused).
  - `flag(key)`: truthiness, default false.
  - `list_of_text(key)`: a list of text or `None`.
- **`decode(text)`**: the text to a `Request`. Empty text is an empty request; anything that is not a JSON object is `bad_request`.
- **`encode(payload)`**: JSON text, not ASCII-escaped, `allow_nan=False` (a stray NaN is a bug, not a silent `null`); values JSON cannot hold are written as text.
- **`problem(message)`**: an engine `Message` as the JSON problem (`level`, `code`, `node`, `detail`, `text`). The text uses `HOST_TEMPLATES` for host codes and the engine's templates otherwise, so errors stay data until they are displayed.
- **`ok(**payload)`** builds `{"ok": true, …}`; **`failed(*messages)`** builds `{"ok": false, "problems": […]}`; `failed_with(error)` does the same from an `EngineError`.
- **`HOST_TEMPLATES`**: templates for the codes the host adds: `bad_request`, `run_busy`, `no_result`, `unknown_node`, `file_write_failed`, `clipboard_empty`.
