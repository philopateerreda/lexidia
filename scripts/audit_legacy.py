"""Generate a read-only, per-file audit of the complete legacy repository."""

import ast
import hashlib
import json
import re
import sqlite3
import struct
import zipfile
import zlib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

if __package__:
    from scripts.legacy_audit_narrative import NARRATIVE
else:
    from legacy_audit_narrative import NARRATIVE

LEGACY_ROOT = Path(r"D:\progs\IDE\MainProjs\NLP\textAnalytics")
OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "LEGACY_AUDIT.md"
TEXT_SUFFIXES = {
    ".bat",
    ".cfg",
    ".css",
    ".csv",
    ".dockerignore",
    ".gitattributes",
    ".gitignore",
    ".html",
    ".ini",
    ".j2",
    ".js",
    ".json",
    ".jsonl",
    ".log",
    ".md",
    ".ps1",
    ".py",
    ".spec",
    ".sql",
    ".srt",
    ".svg",
    ".toml",
    ".ts",
    ".txt",
    ".xml",
    ".yaml",
    ".yml",
}


@dataclass(slots=True)
class AuditEntry:
    """Hold one file's full-read identity, structural inspection, and disposition."""

    path: str
    size: int
    digest: str
    detail: str
    fate: str
    error: bool = False


def _clean(value: object, limit: int = 240) -> str:
    text = re.sub(r"\s+", " ", str(value)).replace("|", "\\|").strip()
    return text[: limit - 1] + "…" if len(text) > limit else text


def _decode(data: bytes) -> tuple[str, str] | None:
    if b"\x00" in data[:8192]:
        return None
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return None


def _python_detail(source: str) -> str:
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return f"Python text; syntax parse failed at line {error.lineno}: {error.msg}"
    definitions = [
        f"{'class' if isinstance(node, ast.ClassDef) else 'def'} {node.name}"
        for node in tree.body
        if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
    ]
    imports: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(node.module or "." * node.level)
    import_names = ", ".join(imports[:8]) or "none"
    definition_names = ", ".join(definitions[:12]) or "none"
    return _clean(
        f"Python AST ok; {len(source.splitlines())} lines; imports={import_names}; "
        f"top-level={definition_names}"
    )


def _text_detail(path: Path, data: bytes) -> str:
    decoded = _decode(data)
    if decoded is None:
        return f"binary/non-text; first 16 bytes={data[:16].hex() or 'empty'}"
    source, encoding = decoded
    if path.suffix.lower() == ".py":
        return f"{_python_detail(source)}; encoding={encoding}"
    if not source:
        return f"empty text; encoding={encoding}"
    summary = f"text {encoding}; lines={len(source.splitlines())}; chars={len(source)}"
    if path.suffix.lower() == ".json":
        try:
            value = json.loads(source)
            keys = list(value)[:12] if isinstance(value, dict) else []
            summary += f"; JSON {type(value).__name__}; keys={keys}"
        except json.JSONDecodeError as error:
            summary += f"; JSON parse failed line={error.lineno}"
    elif path.suffix.lower() == ".srt":
        cue_count = len(re.findall(r"^\d+\s*$", source, re.MULTILINE))
        summary += f"; numeric cue markers={cue_count}"
    first = next((line.strip() for line in source.splitlines() if line.strip()), "")
    return _clean(f"{summary}; first={first}")


def _sqlite_detail(path: Path) -> str:
    uri = f"file:{path.as_posix()}?mode=ro&immutable=1"
    connection = sqlite3.connect(uri, uri=True)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        tables = connection.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        counts = {
            name: connection.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
            for name, _sql in tables
            if name.isidentifier()
        }
        schemas = "; ".join(f"{name}: {_clean(sql, 100)}" for name, sql in tables)
        return _clean(f"SQLite integrity={integrity[0]}; rows={counts}; schema={schemas}", 500)
    finally:
        connection.close()


def _zip_detail(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        metadata = next((name for name in names if name.endswith(".dist-info/METADATA")), None)
        identity = ""
        if metadata:
            text = archive.read(metadata).decode("utf-8", errors="replace")
            fields = [
                line
                for line in text.splitlines()
                if line.startswith(("Name:", "Version:", "Summary:", "License"))
            ]
            identity = "; ".join(fields[:8])
        return _clean(f"ZIP ok; members={len(names)}; {identity}; first={names[:4]}")


def _binary_detail(path: Path, data: bytes) -> str:
    if data.startswith(b"SQLite format 3\x00"):
        return _sqlite_detail(path)
    if data.startswith(b"%PDF-"):
        pages = len(re.findall(rb"/Type\s*/Page\b", data))
        title = re.search(rb"/Title\s*\(([^)]{0,160})\)", data)
        label = title.group(1).decode("latin-1", errors="replace") if title else "not found"
        return _clean(f"PDF header={data[:8].decode('ascii')}; page objects={pages}; Title={label}")
    if zipfile.is_zipfile(path):
        return _zip_detail(path)
    if path.suffix.lower() == ".pyc" and len(data) >= 16:
        flags, timestamp, source_size = struct.unpack("<III", data[4:16])
        stamp = (
            datetime.fromtimestamp(timestamp, UTC).isoformat() if flags & 1 == 0 else "hash-based"
        )
        return (
            f"Python bytecode header; magic={data[:4].hex()}; flags={flags}; "
            f"timestamp={stamp}; source_size={source_size}"
        )
    if data.startswith(b"MZ") and len(data) >= 64:
        offset = struct.unpack_from("<I", data, 60)[0]
        if data[offset : offset + 4] == b"PE\x00\x00":
            machine, sections, stamp = struct.unpack_from("<HHI", data, offset + 4)
            return f"PE executable; machine=0x{machine:04x}; sections={sections}; timestamp={stamp}"
    if data.startswith(b"\x7fELF") and len(data) >= 20:
        machine = struct.unpack_from("<H", data, 18)[0]
        return f"ELF binary; class={data[4]}; endian={data[5]}; machine={machine}"
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        return f"PNG image; dimensions={width}x{height}"
    return (
        f"binary type suffix={path.suffix or 'none'}; first 24 bytes={data[:24].hex() or 'empty'}"
    )


def _git_object_detail(data: bytes) -> str:
    try:
        unpacked = zlib.decompress(data)
        header, _separator, body = unpacked.partition(b"\x00")
        kind, size = header.decode("ascii").split(" ", 1)
        return _clean(
            f"Git loose object type={kind}; declared bytes={size}; body prefix={body[:50]!r}"
        )
    except (zlib.error, UnicodeError, ValueError) as error:
        return f"Git object inspected; loose-object decode failed: {error}"


def _fate(relative: Path) -> str:
    path = relative.as_posix()
    if relative.parts[0] == ".git":
        return "dropped: legacy Git internals/history are not product source"
    if ".venv" in relative.parts:
        return "dropped: clean pinned .venv replaces the legacy interpreter and packages"
    if path == "spacy_project/src/main.py":
        return (
            "refactored: NLP filtering/OOP/wordfreq and sqlite3.backup concepts; "
            "monolith/config/schema dropped"
        )
    if path == "basic/main.py":
        return "dropped: NLTK implementation and hard-coded paths are forbidden by A7"
    if path == "spacy_project/src/run_analysis.py":
        return "dropped: Docker exec wrapper replaced by Python launch/migration scripts"
    if path.endswith(
        ("config.ini", "requirements.txt", "Dockerfile", "docker-compose.yml", ".bat")
    ):
        return (
            "replaced: centralized Settings, pinned dependencies, Python scripts, "
            "and Python 3.12 container"
        )
    if relative.suffix.lower() in {".db", ".pyc"}:
        return (
            "inspected only: no binary data committed; compatible words can use optional importer"
        )
    if relative.suffix.lower() in {".txt", ".srt", ".pdf"}:
        return "dropped: corpus/output/input content is not copied into Lexidia"
    if relative.suffix.lower() in {".md", ".gitignore", ".gitattributes", ".dockerignore", ".spec"}:
        return "synthesized: useful operational ideas rewritten for the frozen architecture"
    return "dropped: legacy generated/configuration artifact is outside the frozen P0 design"


def _inspect(path: Path, relative: Path) -> AuditEntry:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    is_git_metadata = relative.parts[0] == ".git" and "objects" not in relative.parts
    is_named_text = path.name in {
        "HEAD",
        "exclude",
        "COMMIT_EDITMSG",
        ".gitignore",
        ".gitattributes",
        ".dockerignore",
        "Dockerfile",
    }
    try:
        if relative.parts[0] == ".git" and "objects" in relative.parts and len(relative.name) == 38:
            detail = _git_object_detail(data)
        elif is_git_metadata or path.suffix.lower() in TEXT_SUFFIXES or is_named_text:
            detail = _text_detail(relative, data)
        else:
            detail = _binary_detail(path, data)
        return AuditEntry(relative.as_posix(), len(data), digest, detail, _fate(relative))
    except Exception as error:
        return AuditEntry(
            relative.as_posix(),
            len(data),
            digest,
            f"unreadable inspection: {error}",
            _fate(relative),
            True,
        )


def _header(entries: list[AuditEntry], total_bytes: int) -> str:
    errors = sum(entry.error for entry in entries)
    generated = datetime.now(UTC).isoformat(timespec="seconds")
    scope = f"""# Legacy Audit

## Scope and method

- Source: `{LEGACY_ROOT}`; treated as strictly read-only. Generated: `{generated}`.
- Inventory covers **{len(entries):,} files**, **{total_bytes:,} bytes**, including
  `.git/`, the legacy `.venv/`, databases, PDFs, bytecode, model/package data,
  corpora, logs, and outputs.
- Every file was opened and read in full for SHA-256. Text was decoded and
  summarized; Python source was AST-parsed where possible. SQLite files were
  opened with read-only immutable URIs and inspected for integrity, schema, and
  row counts. ZIP/wheel archives were opened and metadata read. PDFs received
  structural header/page-object/metadata inspection. PE/ELF/PNG/PYC files received
  format-header inspection. Git loose objects were decompressed and typed.
- **{errors} inspection error(s)** are recorded inline below. A full-read SHA
  exists even when a specialized parser cannot interpret an artifact.

"""
    return scope + NARRATIVE


def main() -> int:
    """Audit every legacy file and write the comprehensive Markdown report."""
    files = sorted(path for path in LEGACY_ROOT.rglob("*") if path.is_file())
    entries: list[AuditEntry] = []
    total_bytes = 0
    for path in files:
        relative = path.relative_to(LEGACY_ROOT)
        total_bytes += path.stat().st_size
        try:
            entries.append(_inspect(path, relative))
        except (OSError, PermissionError) as error:
            entries.append(
                AuditEntry(
                    relative.as_posix(),
                    path.stat().st_size,
                    "unavailable",
                    f"unreadable file: {error}",
                    _fate(relative),
                    True,
                )
            )
    lines = [_header(entries, total_bytes)]
    lines.extend(
        f"| `{entry.path}` | {entry.size} | `{entry.digest}` | {entry.detail} | {entry.fate} |\n"
        for entry in entries
    )
    OUTPUT.write_text("".join(lines), encoding="utf-8", newline="\n")
    errors = sum(entry.error for entry in entries)
    print(f"Audited {len(entries)} files ({total_bytes} bytes); errors={errors}")
    print(f"Wrote {OUTPUT}")
    return 1 if any(entry.error for entry in entries) else 0


if __name__ == "__main__":
    raise SystemExit(main())
