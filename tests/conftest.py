"""Pytest configuration: ensure the local src/ package is importable."""

import sys
from pathlib import Path

# Insert the repo's src/ directory on sys.path so `fpl_bot` resolves
# without requiring `pip install -e .` for local test runs.
_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
