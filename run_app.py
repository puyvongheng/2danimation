"""Direct launcher for 2D Cartoon Animation Studio (supports double-clicking .anim files)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _bootstrap() -> int:
    if getattr(sys, "frozen", False):
        root = Path(sys.executable).resolve().parent
    else:
        root = Path(__file__).resolve().parent
    # Resolve any file path arguments before changing working directory
    resolved_args = [sys.argv[0]]
    for arg in sys.argv[1:]:
        p = Path(arg)
        if not p.is_absolute() and p.exists():
            resolved_args.append(str(p.resolve()))
        else:
            resolved_args.append(arg)
    sys.argv = resolved_args

    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    os.chdir(root_str)

    from src.main import main

    return main()


if __name__ == "__main__":
    raise SystemExit(_bootstrap())
