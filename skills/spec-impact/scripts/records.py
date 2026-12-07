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


REPORT_STEM_PATTERN = r"\d{8}T\d{12}Z-[0-9a-f]{32}"
EVIDENCE_REPORT_SUFFIX = "-evidence.html"
EVIDENCE_REPORT_PATTERN = REPORT_STEM_PATTERN + re.escape(EVIDENCE_REPORT_SUFFIX)
REPORT_NAME_PATTERN = rf"{REPORT_STEM_PATTERN}\.(?:md|html)|{EVIDENCE_REPORT_PATTERN}"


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
    # A flushed journal makes the run recoverable even if only one output was
    # published before the writer died. Every API reader and writer replays it
    # under the same project lock.
    journal = directory / ".pending"
    if not journal.exists():
        return
    pending = json.loads(journal.read_bytes())
    reports = pending.get("reports")
    if reports is None:
        reports = {pending["report_name"]: pending["report"]}
    if not isinstance(reports, dict) or not reports or any(
        not re.fullmatch(REPORT_NAME_PATTERN, name)
        or not isinstance(contents, str)
        for name, contents in reports.items()
    ):
        raise ValueError(f"Invalid reports in pending save: {journal}")
    reports_directory = directory / "reports"
    reports_directory.mkdir(exist_ok=True)
    outputs = {reports_directory / name: contents for name, contents in reports.items()}
    for report, contents in outputs.items():
        if report.exists() and report.read_bytes() != contents.encode("utf-8"):
            raise ValueError(f"Pending save conflicts with an existing report: {report}")
    _atomic_write(directory / "architecture.md", pending["architecture"])
    for report, contents in outputs.items():
        if not report.exists():
            _atomic_write(report, contents)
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
    markdown_stems = {path.stem for path in reports if path.suffix.lower() == ".md"}
    history = [str(path) for path in reports
               if not re.fullmatch(EVIDENCE_REPORT_PATTERN, path.name)
               and (path.suffix.lower() == ".md" or path.stem not in markdown_stems)]
    return {
        "directory": str(directory),
        "architecture": str(architecture) if has_architecture else None,
        "reports": [str(path) for path in reports],
        "history": history,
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
    return publish_reports(workspace, architecture, expected_generation, markdown=_read_draft(report))


def new_report_stem() -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    return f"{timestamp}-{uuid4().hex}"


def publish_reports(
    workspace: Path, architecture: Path, expected_generation: str, *,
    markdown: str, html: str | None = None, evidence_html: str | None = None, stem: str | None = None,
) -> dict:
    """Publish the analysis and its architecture update if the baseline still matches."""
    if stem is not None and not re.fullmatch(REPORT_STEM_PATTERN, stem):
        raise ValueError("Invalid report stem")
    if evidence_html is not None and html is None:
        raise ValueError("An evidence view requires an HTML report")
    directory = _project_directory(workspace)
    architecture_text = _read_draft(architecture)
    directory.mkdir(parents=True, exist_ok=True)
    with _project_lock(directory):
        _finish_pending_save(directory)
        if _snapshot(directory)["generation"] != expected_generation:
            raise ValueError("Project generation changed. Read project records and reassess before saving.")

        stem = stem or new_report_stem()
        markdown_name = f"{stem}.md"
        name = markdown_name
        reports = {markdown_name: markdown}
        if html is not None:
            name = f"{stem}.html"
            reports[name] = html
        evidence_path = {}
        if evidence_html is not None:
            evidence_name = f"{stem}{EVIDENCE_REPORT_SUFFIX}"
            reports[evidence_name] = evidence_html
            evidence_path["evidence_html"] = str(directory / "reports" / evidence_name)
        pending = {"reports": reports, "architecture": architecture_text}
        _atomic_write(directory / ".pending", json.dumps(pending, ensure_ascii=False))
        _finish_pending_save(directory)
        return {
            **_snapshot(directory),
            "report": str(directory / "reports" / name),
            "markdown": str(directory / "reports" / markdown_name),
            **evidence_path,
        }
