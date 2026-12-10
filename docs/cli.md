# Command line (`src/runtime/__main__.py`)

```
runtime                      open the web designer with a new workflow
runtime web [file.flow]      the same, optionally with a workflow
runtime web --static         use the built web files; never start a dev server
runtime design [file.flow]   open the Qt designer, optionally with a workflow
runtime run file.flow        run a workflow headless and print a report
python -m runtime ...        the same, without the installed script
```

## The web designer (no command, or `web`)

Opens the new React designer in a Qt web view ([webui/README.md](webui/README.md)). Which frontend it loads, in order ([webui/app.md](webui/app.md)):

1. `RUNTIME_WEB_DEV=<url>` in the environment: that URL (a dev server you started yourself).
2. Otherwise, if Node.js (`npm`) is installed: `npm install` runs in `web/` when `web/node_modules` is missing, then a Vite dev server starts as a child process on a free port, and the window opens once it answers. It is stopped when the window closes. `--static` skips this step.
3. Otherwise the files built by `npm run build` in `web/` (`src/runtime/webui/static`).
4. If none of these exists, the window explains what to run, and the terminal says: run `npm run build` in `web/`.

The Qt designer (`design`) is unchanged and does not use any of this.
## `run`

1. Loads the workflow. If the file is not a workflow, it prints the message and exits with code **2**.
2. Runs it with `Context(base_dir = folder of the .flow file)`, so relative paths resolve against the workflow file, the same as in the designer.
3. Prints one line per tool that produced data, showing every output port and its row count.
4. Prints every message (`INFO`, `WARNING`, `ERROR`) with its node id. Errors go to stderr.
5. Exits with **0** when no error was reported, otherwise **1**. This makes it usable from schedulers and CI.

Qt and the designers are imported only for `design`, `web` or no command, so `run` never loads Qt.
