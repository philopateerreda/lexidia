"""Static frontend module integrity and frozen interaction contracts."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS_ROOT = ROOT / "frontend" / "static" / "js"


def test_all_frontend_module_imports_resolve() -> None:
    """Every relative static and dynamic ES-module import points to a real file."""
    imports: list[tuple[Path, str]] = []
    for path in JS_ROOT.rglob("*.js"):
        source = path.read_text(encoding="utf-8")
        specifiers = re.findall(r'from\s+"([^"]+)"', source)
        specifiers += re.findall(r'import\("([^"]+)"\)', source)
        imports.extend((path, specifier) for specifier in specifiers)
    assert imports
    for path, specifier in imports:
        if specifier.startswith("."):
            assert (path.parent / specifier).resolve().is_file(), f"{path}: {specifier}"


def test_frontend_fetch_capture_and_review_contracts() -> None:
    """The sole fetch wrapper, two capture gestures, and keyboard review remain wired."""
    fetch_users = [
        path.relative_to(ROOT).as_posix()
        for path in JS_ROOT.rglob("*.js")
        if re.search(r"\bfetch\s*\(", path.read_text(encoding="utf-8"))
    ]
    assert fetch_users == ["frontend/static/js/core/api.js"]
    capture = (JS_ROOT / "components" / "wordCapture.js").read_text(encoding="utf-8")
    assert '"dblclick"' in capture and '"mouseup"' in capture
    assert "words.length > 3" in capture
    review = (JS_ROOT / "pages" / "review.js").read_text(encoding="utf-8")
    assert 'event.code === "Space"' in review
    assert '["1", "2", "3", "4"].includes(event.key)' in review
    assert 'document.querySelector("dialog[open]")' in review
    assert 'target?.closest("button, a")' in review
    dom = (JS_ROOT / "core" / "dom.js").read_text(encoding="utf-8")
    render = dom[dom.index("function renderMarked") :]
    assert "escapeHtml(value)" in render
    assert render.index("escapeHtml(value)") < render.index("innerHTML")
