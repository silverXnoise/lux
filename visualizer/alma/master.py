"""Finds the frozen master show, whose set, lasers and scenes this one reuses."""

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "isam-master"
for p in (ROOT, ROOT.parent / "console"):
    if str(p) not in sys.path:
        sys.path.append(str(p))  # after this folder, so our motion.py wins


def load(name):
    """A master module that this folder has its own version of."""
    spec = importlib.util.spec_from_file_location(f"master_{name}", ROOT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
