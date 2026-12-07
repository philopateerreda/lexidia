"""Static repository, AST, layering, and frontend checks for the quality gate."""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = ROOT / "backend" / "app"
ALLOWED_DIRECTORIES = {"backend", "frontend", "data", "scripts", "tests", "docs"}
ALLOWED_HIDDEN = {".git", ".github", ".qoder", ".venv"}
ALLOWED_FILES = {
    "AGENTS.md",
    "README.md",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    ".env.example",
    ".gitignore",
    ".editorconfig",
    ".dockerignore",
    ".pre-commit-config.yaml",
    "Dockerfile",
    "docker-compose.yml",
}
P0_REQUIRED = {
    "backend/app/main.py",
    "backend/app/core/config.py",
    "backend/app/core/database.py",
    "backend/app/nlp/analyzer.py",
    "backend/migrations/versions/20261206_0001_create_users.py",
    "scripts/setup_nlp_data.py",
    "scripts/check_gate.py",
    "scripts/smoke_test.py",
    "docs/LEGACY_AUDIT.md",
    "docs/reports/P0.md",
    "Dockerfile",
    "docker-compose.yml",
}
TEXT_SUFFIXES = {".css", ".html", ".js", ".mjs", ".svg", ".txt"}


def check_root_layout(phase: str) -> list[str]:
    """Enforce the frozen root, allowing only the documented local .venv exception."""
    failures: list[str] = []
    for entry in ROOT.iterdir():
        allowed = (
            entry.name in ALLOWED_FILES
            if entry.is_file()
            else entry.name in ALLOWED_DIRECTORIES | ALLOWED_HIDDEN
        )
        if not allowed:
            failures.append(f"Unexpected root entry: {entry.name}")
    if phase == "P0":
        failures.extend(
            f"Missing P0 file: {path}"
            for path in sorted(P0_REQUIRED)
            if not (ROOT / path).is_file()
        )
    return failures


def _display(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _function_start(node: ast.AST) -> int:
    decorators = getattr(node, "decorator_list", [])
    return min([node.lineno, *(decorator.lineno for decorator in decorators)])  # type: ignore[attr-defined]


def _is_abstract_method(node: ast.Raise, parents: dict[ast.AST, ast.AST]) -> bool:
    current = parents.get(node)
    while current is not None and not isinstance(current, ast.FunctionDef | ast.AsyncFunctionDef):
        current = parents.get(current)
    if current is None:
        return False
    return any(
        (isinstance(decorator, ast.Name) and decorator.id == "abstractmethod")
        or (isinstance(decorator, ast.Attribute) and decorator.attr == "abstractmethod")
        for decorator in current.decorator_list
    )


def _signature_errors(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    arguments = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
    missing = [
        arg.arg for arg in arguments if arg.arg not in {"self", "cls"} and arg.annotation is None
    ]
    if node.args.vararg and node.args.vararg.annotation is None:
        missing.append(node.args.vararg.arg)
    if node.args.kwarg and node.args.kwarg.annotation is None:
        missing.append(node.args.kwarg.arg)
    errors = [f"missing type on argument '{name}'" for name in missing]
    if node.returns is None:
        errors.append("missing return type")
    return errors


def _scan_python(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    failures: list[str] = []
    lines = source.splitlines()
    if len(lines) > 320:
        failures.append(f"{_display(path)}: {len(lines)} lines exceeds 320")
    if re.search(r"\b(?:TODO|FIXME)\b", source):
        failures.append(f"{_display(path)}: banned marker")
    if path.name == "__init__.py" and len((ast.get_docstring(tree) or "").splitlines()) != 1:
        failures.append(f"{_display(path)}: package docstring must be one line")
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            length = node.end_lineno - _function_start(node) + 1
            if length > 55:
                failures.append(
                    f"{_display(path)}:{node.lineno}: function {node.name} is {length} lines"
                )
            if not node.name.startswith("_") and not ast.get_docstring(node):
                failures.append(f"{_display(path)}:{node.lineno}: public function lacks docstring")
            failures.extend(
                f"{_display(path)}:{node.lineno}: {error}" for error in _signature_errors(node)
            )
        elif (
            isinstance(node, ast.ClassDef)
            and not node.name.startswith("_")
            and not ast.get_docstring(node)
        ):
            failures.append(f"{_display(path)}:{node.lineno}: public class lacks docstring")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "print"
        ):
            failures.append(
                f"{_display(path)}:{node.lineno}: print() is banned in application code"
            )
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            failures.append(f"{_display(path)}:{node.lineno}: bare except is banned")
        elif (
            isinstance(node, ast.Raise)
            and node.exc is not None
            and "NotImplementedError" in ast.dump(node.exc)
            and not _is_abstract_method(node, parents)
        ):
            failures.append(
                f"{_display(path)}:{node.lineno}: NotImplementedError outside abstract method"
            )
    return failures


def _resolved_module(path: Path, node: ast.ImportFrom) -> str:
    if node.level == 0:
        return node.module or ""
    relative = path.relative_to(ROOT)
    parts = list(relative.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    else:
        parts.pop()
    if node.level > 1:
        parts = parts[: -(node.level - 1)]
    return ".".join([*parts, node.module or ""])


def _imports(path: Path, tree: ast.AST) -> list[str]:
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = _resolved_module(path, node)
            modules.append(module)
            modules.extend(f"{module}.{alias.name}" for alias in node.names if alias.name != "*")
    return modules


def _matches(modules: list[str], banned: tuple[str, ...]) -> str | None:
    return next(
        (
            module
            for module in modules
            for prefix in banned
            if module == prefix or module.startswith(f"{prefix}.")
        ),
        None,
    )


def _layering_errors(path: Path, tree: ast.AST) -> list[str]:
    relative = path.relative_to(APP_ROOT)
    area = relative.parts[0]
    modules = _imports(path, tree)
    banned: tuple[str, ...] = ()
    if area in {"api", "web"}:
        banned = ("sqlalchemy", "backend.app.models", "app.models")
    elif area == "services":
        banned = ("fastapi", "backend.app.api", "backend.app.web", "app.api", "app.web")
    elif area in {"nlp", "llm"}:
        banned = (
            "backend.app.models",
            "backend.app.core.database",
            "app.models",
            "app.core.database",
        )
    imported = _matches(modules, banned)
    return [f"{_display(path)}: layering violation imports {imported}"] if imported else []


def _first_party_python() -> list[Path]:
    return [
        path for folder in ("backend", "scripts", "tests") for path in (ROOT / folder).rglob("*.py")
    ]


def check_python() -> list[str]:
    """Run size, hygiene, signature, layering, and FSRS confinement checks."""
    failures: list[str] = []
    for path in sorted(APP_ROOT.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, UnicodeError, SyntaxError) as error:
            failures.append(f"{_display(path)}: cannot parse: {error}")
            continue
        failures.extend(_scan_python(path))
        failures.extend(_layering_errors(path, tree))
    allowed_scheduler = APP_ROOT / "services" / "flashcards" / "scheduler.py"
    for path in _first_party_python():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        if path != allowed_scheduler and _matches(_imports(path, tree), ("fsrs",)):
            failures.append(f"{_display(path)}: fsrs import is confined to scheduler.py")
    return failures


def _render_marked_bounds(source: str) -> tuple[int, int] | None:
    match = re.search(r"(?:export\s+)?function\s+renderMarked\s*\([^)]*\)\s*\{", source)
    if match is None:
        return None
    opening = source.index("{", match.start(), match.end())
    quote = ""
    escaped = False
    depth = 0
    for index in range(opening, len(source)):
        character = source[index]
        if escaped:
            escaped = False
            continue
        if character == "\\":
            escaped = True
        elif quote:
            if character == quote:
                quote = ""
        elif character in "'\"`":
            quote = character
        elif character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth == 0:
                return opening, index
    return None


def check_frontend() -> list[str]:
    """Reject banned frontend constructs, including innerHTML outside renderMarked."""
    failures: list[str] = []
    vendor_dir = ROOT / "frontend" / "static" / "vendor"
    for path in sorted((ROOT / "frontend").rglob("*")):
        if vendor_dir in path.parents:
            continue
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        source = path.read_text(encoding="utf-8")
        if re.search(r"\b(?:TODO|FIXME)\b|console\.log|onclick\s*=", source, re.IGNORECASE):
            failures.append(f"{_display(path)}: banned frontend pattern")
        bounds = (
            _render_marked_bounds(source)
            if path == ROOT / "frontend" / "static" / "js" / "core" / "dom.js"
            else None
        )
        for match in re.finditer(r"\.innerHTML\b", source):
            if bounds is None or not bounds[0] < match.start() < bounds[1]:
                failures.append(f"{_display(path)}: innerHTML outside renderMarked()")
    return failures
