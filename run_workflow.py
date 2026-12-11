# docs/cli.md
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from workflow.__main__ import main

sys.exit(main())
