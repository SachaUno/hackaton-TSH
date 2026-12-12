"""Lettre-feuilleton : agents that write and illustrate the next chapter."""

import sys
from importlib.util import find_spec
from pathlib import Path

# Block A (`letter/`) sits at the repository root. Do not `import letter` here: the name would be
# bound in this package and hide the module storyletter.letter (the printed letter).
if find_spec("letter") is None:  # e.g. `streamlit run app/streamlit_app.py` without `uv sync`
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
