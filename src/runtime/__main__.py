# docs/cli.md
import argparse
import sys
from pathlib import Path

from runtime.engine.executor import run
from runtime.engine.messages import EngineError, Level
from runtime.engine.tool import Context
from runtime.engine.workflow import Workflow
from runtime.tools import REGISTRY


# For claude
def run_headless(path: Path) -> int:
    try:
        workflow = Workflow.load(path)
    except EngineError as error:
        print(error.message().render(), file=sys.stderr)
        return 2
    result = run(workflow, REGISTRY, Context(path.resolve().parent))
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
    parser = argparse.ArgumentParser(prog="runtime", description="Visual data workflows on Polars.")
    commands = parser.add_subparsers(dest="command")
    runner = commands.add_parser("run", help="run a workflow file without opening the designer")
    runner.add_argument("workflow", type=Path)
    designer = commands.add_parser("design", help="open the Qt designer")
    designer.add_argument("workflow", type=Path, nargs="?")
    web = commands.add_parser("web", help="open the web designer (the default)")
    web.add_argument("workflow", type=Path, nargs="?")
    web.add_argument("--static", action="store_true", help="use the built files instead of starting the dev server")
    arguments = parser.parse_args(argv)
    if arguments.command == "run":
        return run_headless(arguments.workflow)
    if arguments.command == "design":
        from runtime.ui.app import launch

        return launch(arguments.workflow)
    from runtime.webui.app import launch as launch_web

    return launch_web(getattr(arguments, "workflow", None), not getattr(arguments, "static", False))


if __name__ == "__main__":
    sys.exit(main())
