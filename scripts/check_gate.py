"""Run the complete Lexidia lint, format, test, layout, and architecture gate."""

import argparse
import os
import subprocess
import sys

if __package__:
    from scripts._bootstrap import ROOT, reexecute_in_venv
else:
    from _bootstrap import ROOT, reexecute_in_venv

reexecute_in_venv()

from scripts.gate_checks import check_frontend, check_python, check_root_layout  # noqa: E402

_PHASES = ("P0", "P1a", "P1b", "P2a", "P2b", "P3a", "P3b", "P3c", "P4a", "P4b", "P4c", "FINAL")


def _run(command: list[str], timeout: int = 300) -> tuple[bool, str]:
    printable = subprocess.list2cmdline(command)
    print(f"\n$ {printable}", flush=True)
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["RUFF_CACHE_DIR"] = str(ROOT / "data" / "cache" / "ruff")
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"Timed out after {timeout} seconds."
    output = "".join((result.stdout, result.stderr))
    print(output, end="" if output.endswith("\n") else "\n")
    return result.returncode == 0, output


def main() -> int:
    """Execute every gate check and return nonzero if any category fails."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=_PHASES)
    arguments = parser.parse_args()
    failures = [
        *check_root_layout(arguments.phase),
        *check_python(),
        *check_frontend(),
    ]
    print(f"Static gate: {len(failures)} violation(s)")
    for failure in failures:
        print(f"FAIL {failure}")
    commands = [
        [sys.executable, "-m", "ruff", "check", "."],
        [sys.executable, "-m", "ruff", "format", "--check", "."],
        [sys.executable, "-m", "pytest", "-q"],
    ]
    command_results = [_run(command) for command in commands]
    failed_commands = sum(not success for success, _output in command_results)
    if failures or failed_commands:
        print(
            f"\nGate {arguments.phase}: FAIL ({len(failures)} static, {failed_commands} commands)"
        )
        return 1
    print(f"\nGate {arguments.phase}: PASS")
    print("Verified layout, AST, layering, FSRS, frontend, ruff, format, and pytest.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
