# Command line (`src/workflow/__main__.py`)

```
workflow                      open the web designer with a new workflow
workflow web [file.flow]      the same, optionally with a workflow
workflow web --dev            start the Vite dev server from web/ (needs Node.js)
workflow design [file.flow]   open the Qt designer, optionally with a workflow
workflow run file.flow        run a workflow headless and print a report
python -m workflow ...        the same, without the installed script
```

## Running without a command line

`run_workflow.py`, at the top of the repository, starts Workflow when it is run as a file: the editor's Run button (VS Code's "Run Python File") or a double-click. It puts the repository's `src` folder first on the import path and calls `main`, so it works whether or not the package was installed with `pip install -e .`; only the dependencies (Polars, PySide6, fastexcel, xlsxwriter, requests) need to be installed. With no arguments it opens the web designer.

Running `src/workflow/__main__.py` as a file works too when the package is installed. No subpackage of `workflow` may share a name with a standard-library module (which is why the log library is `workflow.logs`), because running that file puts `src/workflow` first on the import path.

## The web designer (no command, or `web`)

Opens the new React designer in a Qt web view ([webui/README.md](webui/README.md)). Which frontend it loads, in order ([webui/app.md](webui/app.md)):

1. `WORKFLOW_WEB_DEV=<url>` in the environment: that URL (a dev server you started yourself).
2. Otherwise, with `--dev` and Node.js (`npm`) installed: `npm install` runs in `web/` when `web/node_modules` is missing, then a Vite dev server starts as a child process on a free port, and the window opens once it answers. It is stopped when the window closes.
3. Otherwise the built UI in `src/workflow/webui/static`, which is committed and packaged, so this is the normal case and needs no Node.js.
4. If the built UI is missing, the window explains what to run, and the terminal says to reinstall Workflow.

The Qt designer (`design`) is unchanged and does not use any of this.
## `run`

1. Loads the workflow. If the file is not a workflow, it prints the message and exits with code **2**.
2. Runs it with `Context(base_dir = folder of the .flow file)`, so relative paths resolve against the workflow file, the same as in the designer. Everything is logged to the day's file in the log folder ([logging/sinks.md](logs/sinks.md)): `catch_everything` ([logging/hooks.md](logs/hooks.md)) is installed first, a file that is not a workflow is logged, and the run is logged under a fresh run id ([engine/executor.md](engine/executor.md#logging)).
3. Prints one line per tool that produced data, showing every output port and its row count.
4. Prints every message (`INFO`, `WARNING`, `ERROR`) with its node id. Errors go to stderr.
5. Exits with **0** when no error was reported, otherwise **1**. This makes it usable from schedulers and CI.

Qt and the designers are imported only for `design`, `web` or no command, so `run` never loads Qt.
