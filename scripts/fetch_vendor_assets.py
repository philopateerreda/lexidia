"""Download pinned third-party frontend vendor assets for offline operation."""

import hashlib
from pathlib import Path

if __package__:
    from scripts._bootstrap import ROOT, reexecute_in_venv
else:
    from _bootstrap import ROOT, reexecute_in_venv

reexecute_in_venv()

import httpx  # noqa: E402

CYTOSCAPE_VERSION = "3.30.2"
CYTOSCAPE_URLS = (
    f"https://cdn.jsdelivr.net/npm/cytoscape@{CYTOSCAPE_VERSION}/dist/cytoscape.min.js",
    f"https://unpkg.com/cytoscape@{CYTOSCAPE_VERSION}/dist/cytoscape.min.js",
)
VENDOR_DIR = ROOT / "frontend" / "static" / "vendor"


def fetch_cytoscape(target_dir: Path = VENDOR_DIR) -> Path:
    """Download the pinned Cytoscape.js UMD bundle into the local vendor directory."""
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "cytoscape.min.js"
    last_error: Exception | None = None
    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        for url in CYTOSCAPE_URLS:
            try:
                response = client.get(url)
                response.raise_for_status()
                content = response.content
                if len(content) < 50_000 or b"cytoscape" not in content[:5_000].lower():
                    raise ValueError(f"Unexpected Cytoscape payload from {url}")
                target.write_bytes(content)
                digest = hashlib.sha256(content).hexdigest()
                print(
                    f"Vendored cytoscape@{CYTOSCAPE_VERSION} -> {target.relative_to(ROOT)} "
                    f"({len(content)} bytes, sha256={digest})"
                )
                return target
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
    raise RuntimeError(f"Unable to vendor Cytoscape.js from pinned mirrors: {last_error}")


def main() -> int:
    """Fetch pinned vendor assets required by interactive frontend views."""
    fetch_cytoscape()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
