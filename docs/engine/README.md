# Engine (`src/workflow/engine`)

The engine knows how to store, plan and run a workflow. It has no idea which tools exist (the registry is passed in) and no UI code.

| Module | Role |
|---|---|
| [workflow.py](workflow.md) | `Workflow`, `Node`, `Connection`: the document, its editing operations and the `.flow` file format |
| [tool.py](tool.md) | `Tool` base class, `Port`, `Inputs`, `Context`: the contract every tool implements |
| [settings.py](settings.md) | `Setting` and `Kind`: how a tool describes its configuration |
| [executor.py](executor.md) | Plans and runs a workflow and attributes each error to its node |
| [cache.py](cache.md) | Node keys and the immutable result cache that lets runs and previews reuse unchanged tools |
| [messages.py](messages.md) | `Message`, `Level`, `EngineError` and the text templates |
| [datatypes.py](datatypes.md) | The data type names users can pick, and casting to them |

`__init__.py` holds only the doc pointer. Import from the modules directly.
