"""Lettre-feuilleton : agents that write and illustrate the next chapter."""

import sys
from pathlib import Path

try:  # block A (`letter/`) sits at the repository root
    import letter  # noqa: F401
except ImportError:  # e.g. `streamlit run app/streamlit_app.py` without `uv sync`
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
