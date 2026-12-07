# ====== Code Summary ======
# The one import-path setup of the repository tests: the scripts' package (scripts/repo_tools) and
# the shared test code (tests/support) are imported by name.

# ====== Standard Library Imports ======
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _path in (_ROOT / "scripts", _ROOT / "tests"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
