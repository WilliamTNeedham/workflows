# Tool contract (`engine/tool.py`)

Every tool is a subclass of `Tool` made of class attributes and classmethods. Tools are never instantiated, and all state lives in the node's `config`.

## Class attributes

| Attribute | Meaning |
|---|---|
| `key` | Stable id stored in `.flow` files. Never rename it. |
| `label`, `summary` | Shown in the palette, the canvas and the configuration panel. |
| `category` | Palette group: one of `tools.CATEGORIES`. |
| `icon` | File name in `assets/icons/`. |
| `inputs`, `outputs` | Tuples of `Port`. |
| `settings` | Tuple of `Setting` (see [settings.md](settings.md)). The configuration panel is generated from it. |
| `sink_port` | For tools that write somewhere (Write File): the input whose collected frame is passed to `sink`. |
| `dynamic` | `True` when the tool implements `state`. The web designer asks for the state of a dynamic tool while its settings are open. Default `False`. |

## `Port`

`Port(name, label, multiple=False, optional=False)`. `multiple` lets one input accept many wires (Union). `optional` lets a tool run without that input. `mark` is the first letter of the label. The canvas draws it on the port tab when a tool has more than one port on a side.

## Methods

- `configure(config)`: returns the defaults of every setting, overlaid with the node's config. The executor passes this result to `build`.
- `build(config, inputs, context) -> dict[port name, LazyFrame]`: the tool's logic. It must stay lazy: no `collect`, except where unavoidable (Pivot reads the distinct header values). Raise `EngineError` for user-facing problems. The executor also catches any other exception and reports it against the node.
- `sink(config, frame, context) -> detail dict`: called after collection with the fully computed input. The returned dict feeds the `written` message.
- `fingerprint(config, context) -> JSON-able value or None`: state outside the config and inputs that the output depends on. It goes into the node's [cache key](cache.md). The default is `None`. Read File returns its file's path, modification time and size. A tool that reads anything else from outside must override it, or a changed source will be reused from the cache.
- `state(config, context) -> State`: what the settings panel cannot know from the config alone, read from the outside world (see [State](#state)). The default is empty.
- `require(config, key)`: returns a non-empty setting value, or raises `missing_setting` with the setting's label.
- `input_port(name)` / `output_port(name)`: look up a port.

## State

`State(values, choices)` is what a `dynamic` tool tells the panel about its current config:

- `values`: derived config values. The panel evaluates `visible_when` and `also_when` against the stored config overlaid with these, so a setting can depend on something the tool works out. Read File reports `format` (the detected format while `format` is `auto`) and `source` (`one` or `many` files).
- `choices`: `{setting key: [text, …]}` suggestions for `suggest` settings, such as a workbook's sheet and table names.

`state` must not raise: when something is not available yet (no file chosen, unreadable file) it returns less. It reads the file system, so the web designer asks for it as a job ([bridge](../webui/bridge.md)), never on the UI thread.

## Helpers

- `Inputs`: `one(port)`, `many(port)`, `has(port)` over the frames wired into each input, in wiring order.
- `Context(base_dir)`: `resolve(path)` makes a relative path absolute against the workflow's folder.
- `column_names(frame)`, `require_columns(frame, names)`: schema checks that raise `missing_column`.
- `Registry`: the type of a tool registry, `Mapping[str, type[Tool]]`.

## Adding a tool

1. Create `src/workflow/tools/<name>.py` with a `Tool` subclass.
2. Add an SVG to `src/workflow/assets/icons/`.
3. Add the class to `TOOLS` in `src/workflow/tools/__init__.py`.
4. Write `docs/tools/<name>.md` and a test in `tests/test_tools.py`.

No UI code is needed.
