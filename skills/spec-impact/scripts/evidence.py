"""Verify evidence excerpts against the files identified by a manifest."""

from collections import Counter
from pathlib import Path, PureWindowsPath


class UnverifiedEvidenceError(ValueError):
    def __init__(self, results):
        super().__init__("Recheck the unverified evidence and update the analysis before saving.")
        self.results = results


def required_text(mapping: dict, field: str) -> str:
    value = mapping.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value


def declared_path(manifest: dict, group: str, alias: str, base: Path) -> Path:
    declarations = manifest.get(group)
    if not isinstance(declarations, dict) or alias not in declarations:
        raise ValueError(f"{group} does not declare {alias!r}")
    return (base / required_text(declarations, alias)).resolve()


def lines(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.removesuffix("\n").split("\n") if normalized else []


def verify_code(manifest: dict, entry: dict, base: Path, quote: str) -> None:
    root = declared_path(manifest, "roots", required_text(entry, "root"), base)
    relative = required_text(entry, "path")
    relative_path = Path(relative)
    if relative_path.anchor or PureWindowsPath(relative).anchor:
        raise ValueError("path must be relative to the repository root")

    path = (root / relative_path).resolve()
    if not path.is_relative_to(root):
        raise ValueError("path resolves outside the repository root")
    if not path.is_file():
        raise ValueError("path does not identify a readable source file")

    start, end = entry.get("start"), entry.get("end")
    if type(start) is not int or type(end) is not int or not 1 <= start <= end:
        raise ValueError("start and end must be one-based inclusive line numbers")

    source = lines(path.read_text(encoding="utf-8-sig"))
    if end > len(source):
        raise ValueError(f"line range exceeds the file's {len(source)} lines")
    if lines(quote) != source[start - 1 : end]:
        raise ValueError("quote does not match the source at the supplied line range")


def verify_entry(manifest: dict, entry: dict, base: Path, ids: Counter, document_cache: dict) -> None:
    if not isinstance(entry, dict):
        raise ValueError("evidence item must be an object")
    identifier = required_text(entry, "id")
    if ids[identifier] > 1:
        raise ValueError(f"duplicate evidence ID {identifier!r}")

    kind = required_text(entry, "kind")
    quote = required_text(entry, "quote")
    if kind == "code":
        verify_code(manifest, entry, base, quote)
    elif kind == "document":
        path = declared_path(manifest, "sources", required_text(entry, "source"), base)
        sha256 = required_text(entry, "sha256")
        locator = entry.get("locator")
        if not isinstance(locator, dict):
            raise ValueError("locator must be an object")
        try:
            from documents import DocumentSource
        except ImportError as exc:
            raise ValueError(f"document verification is unavailable ({exc})") from exc
        if path not in document_cache:
            try:
                document_cache[path] = DocumentSource(path)
            except OSError as error:
                document_cache[path] = error
        document = document_cache[path]
        if isinstance(document, OSError):
            raise ValueError(f"Could not read document: {document}") from document
        document.verify(sha256, locator, quote)
    else:
        raise ValueError(f"unsupported evidence kind {kind!r}")


def verify_manifest(manifest: dict, base: Path) -> dict:
    """Check each citation independently using paths relative to the manifest directory."""
    entries = manifest.get("evidence") if isinstance(manifest, dict) else None
    if not isinstance(entries, list) or not entries:
        return {
            "results": [{
                "id": None,
                "status": "unverified",
                "reason": "manifest must contain a non-empty evidence list",
            }],
            "verified": False,
        }

    identifiers = [
        entry.get("id") if isinstance(entry, dict) else None for entry in entries
    ]
    counts = Counter(identifier for identifier in identifiers if isinstance(identifier, str))
    results = []
    document_cache = {}
    for index, (entry, identifier) in enumerate(zip(entries, identifiers), start=1):
        result = {
            "id": identifier if isinstance(identifier, str) else None,
            "index": index,
        }
        try:
            verify_entry(manifest, entry, base, counts, document_cache)
        except (OSError, RuntimeError, ValueError) as exc:
            result.update(status="unverified", reason=str(exc))
        else:
            result.update(status="verified", reason="quote matches the cited source")
        results.append(result)

    return {
        "results": results,
        "verified": all(item["status"] == "verified" for item in results),
    }
