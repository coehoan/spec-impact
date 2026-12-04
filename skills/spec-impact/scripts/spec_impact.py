"""Local helpers for spec-impact. All commands emit UTF-8 JSON."""
import argparse
import json
from pathlib import Path
import sys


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
    save.add_argument("--report", type=Path, required=True)
    save.add_argument("--architecture", type=Path, required=True)
    save.add_argument("--expected-generation", required=True, help="Value from project at run start")
    return parser.parse_args()


def main():
    args = parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        if args.command == "verify":
            from evidence import verify_manifest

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
            from records import save_record

            result = save_record(
                args.workspace, args.report, args.architecture, args.expected_generation
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if args.command == "verify" and not result["verified"] else 0
    except (OSError, ValueError, ImportError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
