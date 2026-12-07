"""Local helpers for spec-impact. All commands emit UTF-8 JSON."""
import argparse
import json
from pathlib import Path
import sys

from evidence import UnverifiedEvidenceError, verify_manifest


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("project", help="Locate the workspace's previous records").add_argument(
        "workspace", type=Path
    )
    commands.add_parser("extract", help="Read locatable text from a source document").add_argument(
        "file", type=Path
    )
    commands.add_parser("verify", help="Compare each citation with its source").add_argument(
        "manifest", type=Path
    )
    save = commands.add_parser("save", help="Publish a report and its architecture snapshot")
    save.add_argument("workspace", type=Path)
    save.add_argument("--analysis", type=Path, help="Structured analysis JSON for Markdown and HTML")
    save.add_argument("--manifest", type=Path, help="Evidence manifest JSON for --analysis")
    save.add_argument("--allow-unverified", action="append", default=[], metavar="EVIDENCE_ID",
                      help="Keep one specific citation unverified after reassessing it. Repeat for each ID.")
    save.add_argument("--report", type=Path, help="Publish an existing Markdown draft")
    save.add_argument("--architecture", type=Path, required=True)
    save.add_argument("--expected-generation", required=True, help="Value from project at run start")
    return parser.parse_args()


def read_object(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return payload


def save(args) -> dict:
    from records import EVIDENCE_REPORT_SUFFIX, new_report_stem, publish_reports, save_record

    if args.report is not None:
        if args.analysis is not None or args.manifest is not None:
            raise ValueError("--report cannot be combined with --analysis or --manifest")
        if args.allow_unverified:
            raise ValueError("--allow-unverified requires --analysis and --manifest")
        return save_record(args.workspace, args.report, args.architecture, args.expected_generation)
    if args.analysis is None or args.manifest is None:
        raise ValueError("Supply --analysis and --manifest to render both formats, or --report for a Markdown draft")

    from html_report import render_reports

    manifest = args.manifest.resolve()
    stem = new_report_stem()
    html, markdown, evidence_html = render_reports(
        read_object(args.analysis), read_object(manifest), manifest.parent,
        allowed_unverified=args.allow_unverified, markdown_name=f"{stem}.md",
        report_name=f"{stem}.html", evidence_name=f"{stem}{EVIDENCE_REPORT_SUFFIX}",
    )
    return publish_reports(args.workspace, args.architecture, args.expected_generation,
                           markdown=markdown, html=html, evidence_html=evidence_html, stem=stem)


def main():
    args = parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        if args.command == "verify":
            manifest = args.manifest.resolve()
            payload = json.loads(manifest.read_text(encoding="utf-8-sig"))
            result = verify_manifest(payload, manifest.parent)
        elif args.command == "extract":
            from documents import extract_document

            result = extract_document(args.file)
        elif args.command == "project":
            from records import project_info

            result = project_info(args.workspace)
        else:
            result = save(args)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if args.command == "verify" and not result["verified"] else 0
    except UnverifiedEvidenceError as exc:
        print(json.dumps({"error": str(exc), "results": exc.results}, ensure_ascii=False), file=sys.stderr)
        return 1
    except (OSError, ValueError, ImportError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
