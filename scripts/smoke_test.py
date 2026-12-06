"""Start an isolated Uvicorn subprocess and verify only the P0 HTTP surface."""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import uuid

if __package__:
    from scripts._bootstrap import ROOT, reexecute_in_venv
else:
    from _bootstrap import ROOT, reexecute_in_venv

reexecute_in_venv()

import httpx  # noqa: E402

from backend.app.core.constants import APP_VERSION  # noqa: E402
from scripts.migrate import upgrade  # noqa: E402


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _wait_for_health(
    client: httpx.Client, url: str, process: subprocess.Popen[bytes]
) -> dict[str, object]:
    deadline = time.monotonic() + 60
    last_error = "server did not respond"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Uvicorn exited early with code {process.returncode}: {last_error}")
        try:
            response = client.get(url)
            if response.status_code == 200:
                payload = response.json()
                if isinstance(payload, dict):
                    return payload
            last_error = f"HTTP {response.status_code}"
        except (httpx.RequestError, ValueError) as error:
            last_error = str(error)
        time.sleep(0.2)
    raise TimeoutError(f"Health endpoint did not become ready within 60 seconds: {last_error}")


def _verify_p0(client: httpx.Client, base_url: str, process: subprocess.Popen[bytes]) -> None:
    payload = _wait_for_health(client, f"{base_url}/api/health", process)
    expected = {
        "status": "ok",
        "version": APP_VERSION,
        "llm_provider": "mock",
        "spacy_model_loaded": True,
    }
    if payload != expected:
        raise AssertionError(f"Unexpected health payload: {payload!r}")
    schema_response = client.get(f"{base_url}/openapi.json")
    schema_response.raise_for_status()
    paths = set(schema_response.json().get("paths", {}))
    if paths != {"/api/health"}:
        raise AssertionError(f"P0 OpenAPI paths differ from health-only scope: {sorted(paths)}")
    if client.get(f"{base_url}/docs").status_code != 200:
        raise AssertionError("Built-in API documentation is unavailable.")
    for unavailable in ("/", "/api/dictionary/search"):
        if client.get(f"{base_url}{unavailable}").status_code != 404:
            raise AssertionError(f"Unexpected future or missing P0 route: {unavailable}")
    print(json.dumps(payload, sort_keys=True))
    print("P0 HTTP surface: health, OpenAPI, and docs verified; future routes absent")


def _run_smoke() -> None:
    work_dir = ROOT / "data" / "cache" / f"smoke_{uuid.uuid4().hex}"
    work_dir.mkdir(parents=True)
    database_path = work_dir / "smoke.db"
    log_path = work_dir / "uvicorn.log"
    environment = os.environ.copy()
    environment.update(
        {
            "ENV": "test",
            "DATABASE_URL": f"sqlite:///{database_path.as_posix()}",
            "DATA_DIR": str(work_dir / "data"),
            "LLM_PROVIDER": "mock",
            "NLP_LAZY_LOAD": "false",
            "PYTHONIOENCODING": "utf-8",
        }
    )
    process: subprocess.Popen[bytes] | None = None
    try:
        upgrade(environment["DATABASE_URL"])
        port = _free_port()
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        with log_path.open("wb") as log:
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                env=environment,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                with httpx.Client(timeout=1.0) as client:
                    _verify_p0(client, f"http://127.0.0.1:{port}", process)
            finally:
                _stop(process)
    finally:
        if process is not None:
            _stop(process)
        if log_path.exists():
            print(log_path.read_text(encoding="utf-8", errors="replace"))
        shutil.rmtree(work_dir, ignore_errors=True)


def main() -> int:
    """Run the finite P0 subprocess smoke test and always clean up its child."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("P0",))
    arguments = parser.parse_args()
    _run_smoke()
    print(f"Smoke {arguments.phase}: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
