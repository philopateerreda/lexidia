"""Re-execute command-line helpers in the repository virtual environment."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
_SENTINEL = "LEXIDIA_VENV_BOOTSTRAPPED"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def reexecute_in_venv() -> None:
    """Switch to `.venv` once on Windows; use the active interpreter elsewhere."""
    if os.name != "nt":
        return
    current = Path(sys.executable).resolve()
    expected = VENV_PYTHON.resolve()
    if current == expected:
        return
    if os.environ.get(_SENTINEL) == "1":
        raise RuntimeError("Virtual-environment bootstrap recursed unexpectedly.")
    if not VENV_PYTHON.is_file():
        raise RuntimeError(
            "The .venv interpreter is missing. Run 'python -m venv .venv' and "
            "install requirements-dev.txt first."
        )
    environment = os.environ.copy()
    environment[_SENTINEL] = "1"
    command = [str(VENV_PYTHON), str(Path(sys.argv[0]).resolve()), *sys.argv[1:]]
    completed = subprocess.run(command, cwd=ROOT, env=environment, check=False)
    raise SystemExit(completed.returncode)
