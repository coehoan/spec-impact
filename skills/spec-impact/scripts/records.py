"""Local project records for the spec-impact workflow."""

import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def _project_directory(workspace: Path) -> Path:
    try:
        workspace = workspace.resolve(strict=True)
    except FileNotFoundError as error:
        raise ValueError(f"Workspace does not exist: {workspace}") from error
    if not workspace.is_dir():
        raise ValueError(f"Workspace is not a directory: {workspace}")

    home_override = os.environ.get("SPEC_IMPACT_HOME")
    home = Path(home_override).expanduser() if home_override else Path.home() / ".spec-impact"
    # Resolving on Windows also retrieves the stored path spelling for case aliases.
    slug = re.sub(r"[^a-z0-9]+", "-", workspace.name.lower()).strip("-")[:50] or "workspace"
    path_hash = hashlib.sha256(os.fsencode(workspace)).hexdigest()
    directory = (home / "projects" / f"{slug}-{path_hash}").resolve()
    if directory.is_relative_to(workspace):
        raise ValueError(f"Project records must be stored outside the workspace: {directory}")
    return directory


@contextmanager
def _project_lock(directory: Path):
    # The OS releases this lock when a process dies. Keep the file in place so
    # every waiter always locks the same underlying file.
    with (directory / ".lock").open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def _read_draft(path: Path) -> str:
    if not path.is_file():
        raise ValueError(f"Draft must be a regular file: {path}")
    try:
        contents = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"Draft must contain UTF-8 text: {path}") from error
    if not contents.removeprefix("\ufeff").strip():
        raise ValueError(f"Draft is empty: {path}")
    return contents


def _atomic_write(path: Path, contents: str) -> None:
    temporary = tempfile.NamedTemporaryFile(dir=path.parent, prefix=".write-", delete=False)
    staged = Path(temporary.name)
    try:
        with temporary:
            temporary.write(contents.encode("utf-8"))
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


def _finish_pending_save(directory: Path) -> None:
    # A flushed journal makes the pair recoverable even if only one output was
    # published before the writer died. Every API reader and writer replays it
    # under the same project lock.
    journal = directory / ".pending"
    if not journal.exists():
        return
    pending = json.loads(journal.read_bytes())
    name = pending["report_name"]
    if not re.fullmatch(r"\d{8}T\d{12}Z-[0-9a-f]{32}\.(?:md|html)", name):
        raise ValueError(f"Invalid report name in pending save: {journal}")
    reports_directory = directory / "reports"
    reports_directory.mkdir(exist_ok=True)
    report = reports_directory / name
    if report.exists() and report.read_bytes() != pending["report"].encode("utf-8"):
        raise ValueError(f"Pending save conflicts with an existing report: {report}")
    _atomic_write(directory / "architecture.md", pending["architecture"])
    if not report.exists():
        _atomic_write(report, pending["report"])
    journal.unlink()


def _snapshot(directory: Path, *, initialized: bool = True) -> dict:
    architecture = directory / "architecture.md"
    has_architecture = initialized and architecture.is_file()
    reports = sorted(
        (path for path in (directory / "reports").glob("*")
         if path.suffix.lower() in {".md", ".html"} and path.is_file()),
        reverse=True,
    ) if initialized else []
    # Report names distinguish runs even when successive architecture files
    # contain identical text. Hash the architecture to detect manual changes.
    architecture_hash = None
    if has_architecture:
        architecture_hash = hashlib.sha256(architecture.read_bytes()).hexdigest()
    record = json.dumps([architecture_hash, [path.name for path in reports]])
    return {
        "directory": str(directory),
        "architecture": str(architecture) if has_architecture else None,
        "reports": [str(path) for path in reports],
        "generation": hashlib.sha256(record.encode("utf-8")).hexdigest(),
    }


def project_info(workspace: Path) -> dict:
    """Return the current project snapshot, recovering an interrupted save if needed."""
    directory = _project_directory(workspace)
    if not directory.exists():
        return _snapshot(directory, initialized=False)
    with _project_lock(directory):
        _finish_pending_save(directory)
        return _snapshot(directory)


def save_record(workspace: Path, report: Path, architecture: Path, expected_generation: str) -> dict:
    """Publish an existing Markdown draft using the original save interface."""
    return publish_report(workspace, _read_draft(report), architecture, expected_generation, suffix=".md")


def publish_report(
    workspace: Path, report_text: str, architecture: Path, expected_generation: str, *, suffix: str
) -> dict:
    """Publish a report and its architecture update if the baseline still matches."""
    if suffix not in {".md", ".html"}:
        raise ValueError(f"Unsupported report suffix: {suffix}")
    directory = _project_directory(workspace)
    architecture_text = _read_draft(architecture)
    directory.mkdir(parents=True, exist_ok=True)
    with _project_lock(directory):
        _finish_pending_save(directory)
        if _snapshot(directory)["generation"] != expected_generation:
            raise ValueError("Project generation changed. Read project records and reassess before saving.")

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        name = f"{timestamp}-{uuid4().hex}{suffix}"
        pending = {"report_name": name, "report": report_text, "architecture": architecture_text}
        _atomic_write(directory / ".pending", json.dumps(pending, ensure_ascii=False))
        _finish_pending_save(directory)
        return {**_snapshot(directory), "report": str(directory / "reports" / name)}
