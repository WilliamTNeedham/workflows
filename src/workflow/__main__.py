# docs/cli.md
import argparse
import sys
import uuid
from pathlib import Path

from workflow.engine.executor import run
from workflow.engine.messages import EngineError, Level
from workflow.engine.tool import Context
from workflow.engine.workflow import Workflow
from workflow.logging.hooks import catch_everything
from workflow.logging.logger import Logger
from workflow.logging.records import Level as LogLevel
from workflow.logging.sinks import file_sink, log_folder
from workflow.tools import REGISTRY


# For claude
def run_headless(path: Path) -> int:
    folder = log_folder()
    log = Logger((file_sink(folder),))
    catch_everything(log, folder)
    try:
        workflow = Workflow.load(path)
    except EngineError as error:
        log.log(LogLevel.ERROR, error.code, error.message().render(), detail={"path": str(path)})
        print(error.message().render(), file=sys.stderr)
        return 2
    result = run(workflow, REGISTRY, Context(path.resolve().parent), log=log.bind(uuid.uuid4().hex, workflow.name))
    for node_id in workflow.nodes:
        frames = result.frames.get(node_id)
        if not frames:
            continue
        node = workflow.nodes[node_id]
        tool = REGISTRY[node.tool]
        counts = ", ".join(f"{port} {frame.height:,} rows" for port, frame in frames.items())
        print(f"  {node_id:<5} {node.note or tool.label:<24} {counts}")
    for message in result.messages:
        where = f"[{message.node}] " if message.node else ""
        stream = sys.stderr if message.level is Level.ERROR else sys.stdout
        print(f"{message.level.value.upper():<8}{where}{message.render()}", file=stream)
    return 0 if result.ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="workflow", description="Visual data workflows on Polars.")
    commands = parser.add_subparsers(dest="command")
    runner = commands.add_parser("run", help="run a workflow file without opening the designer")
    runner.add_argument("workflow", type=Path)
    designer = commands.add_parser("design", help="open the Qt designer")
    designer.add_argument("workflow", type=Path, nargs="?")
    web = commands.add_parser("web", help="open the web designer (the default)")
    web.add_argument("workflow", type=Path, nargs="?")
    web.add_argument("--dev", action="store_true", help="start the Vite dev server from web/ instead of using the built files (needs Node.js)")
    arguments = parser.parse_args(argv)
    if arguments.command == "run":
        return run_headless(arguments.workflow)
    if arguments.command == "design":
        from workflow.ui.app import launch

        return launch(arguments.workflow)
    from workflow.webui.app import launch as launch_web

    return launch_web(getattr(arguments, "workflow", None), getattr(arguments, "dev", False))


if __name__ == "__main__":
    sys.exit(main())
