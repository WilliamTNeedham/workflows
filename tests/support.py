# docs/tests.md
from pathlib import Path

import polars as pl

from workflow.engine.tool import Context, Inputs, Tool

HERE = Context(Path.cwd())


def run_tool(tool: type[Tool], config: dict[str, object], **frames: pl.DataFrame | list[pl.DataFrame]) -> dict[str, pl.DataFrame]:
    gathered = {
        port: [f.lazy() for f in frame] if isinstance(frame, list) else [frame.lazy()]
        for port, frame in frames.items()
    }
    outputs = tool.build(tool.configure(config), Inputs(gathered), HERE)
    return {port: frame.collect() for port, frame in outputs.items()}
