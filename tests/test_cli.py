"""Exercise user-facing commands through the installed-style script path."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "skills/spec-impact/scripts/spec_impact.py"


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name)
        self.workspace = self.scratch / "example"
        self.workspace.mkdir()

    def run_cli(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-B", str(CLI), *map(str, args)],
            cwd=self.scratch,
            env={**os.environ, "SPEC_IMPACT_HOME": str(self.scratch / "history")},
            capture_output=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return json.loads(result.stdout or result.stderr)

    def test_verify_uses_manifest_directory_and_reports_stale_lines(self):
        (self.workspace / "sample.py").write_text("value = '반가워요'\n", encoding="utf-8")
        manifest = self.scratch / "evidence.json"
        manifest.write_text(json.dumps({
            "roots": {"sample": "example"},
            "evidence": [{
                "id": "source", "kind": "code", "root": "sample", "path": "sample.py",
                "start": 1, "end": 1, "quote": "value = '반가워요'",
            }],
        }), encoding="utf-8")
        self.assertTrue(self.run_cli("verify", manifest)["verified"])
        (self.workspace / "sample.py").write_text("value = 2\n", encoding="utf-8")
        self.assertFalse(self.run_cli("verify", manifest, status=1)["verified"])

    def test_extract_from_an_external_directory(self):
        note = self.scratch / "note.txt"
        note.write_text("Standard shipping is free for orders of KRW 30,000 or more.", encoding="utf-8")
        doc = self.run_cli("extract", note)
        self.assertEqual(doc["passages"][0]["text"], "Standard shipping is free for orders of KRW 30,000 or more.")

    def test_save_and_reopen_without_writing_to_the_workspace(self):
        info = self.run_cli("project", self.workspace)
        report = self.scratch / "report.md"
        architecture = self.scratch / "arch.md"
        report.write_text("# Impact\nChange required.\n", encoding="utf-8")
        architecture.write_text("# Architecture\nOne service.\n", encoding="utf-8")
        saved = self.run_cli("save", self.workspace, "--report", report,
                             "--architecture", architecture, "--expected-generation",
                             info["generation"])
        self.assertTrue(Path(saved["report"]).is_file())
        self.assertIn(saved["report"], self.run_cli("project", self.workspace)["reports"])
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_save_requires_a_matching_report_input_pair(self):
        original = self.run_cli("project", self.workspace)
        base = ("save", self.workspace, "--architecture", "arch.md",
                "--expected-generation", original["generation"])
        for options in [(), ("--analysis", "analysis.json"), ("--manifest", "manifest.json"),
                        ("--report", "draft.md", "--analysis", "analysis.json"),
                        ("--report", "draft.md", "--manifest", "manifest.json")]:
            with self.subTest(options=options):
                error = self.run_cli(*base, *options, status=2)
                self.assertIn("--manifest", error["error"])
        self.assertEqual(self.run_cli("project", self.workspace), original)

    def test_saves_both_formats_from_bom_drafts_and_prefers_markdown_history(self):
        source = self.workspace / "seat_limit.py"
        source.write_text("MAX_SEATS = 12\n", encoding="utf-8")
        drafts = self.scratch / "drafts"
        drafts.mkdir()
        analysis = drafts / "analysis.json"
        analysis.write_text(json.dumps({
            "language": "en", "title": "Raise the seat limit", "summary": "Allow twenty seats.",
            "request": "Raise the limit to twenty.", "baseline": "Local snapshot.",
            "coverage": "Reservation service.", "limitations": [],
            "findings": [{
                "id": "limit", "kind": "change", "title": "Reservation limit",
                "summary": "Update the limit.", "reason": "Twelve seats are currently allowed.",
                "check": "Reserve twenty seats.", "evidence": ["line"], "edit_lines": {"line": [1]},
            }],
            "diagram": {
                "lanes": [{"id": "api", "label": "Reservations"}],
                "nodes": [{"id": "reserve", "lane": "api", "column": 0,
                           "label": "Reservation API", "finding": "limit"}],
                "edges": [],
            },
        }), encoding="utf-8-sig")
        manifest = drafts / "evidence.json"
        manifest.write_text(json.dumps({
            "roots": {"service": "../example"},
            "evidence": [{"id": "line", "kind": "code", "root": "service", "path": source.name,
                          "start": 1, "end": 1, "quote": "MAX_SEATS = 12"}],
        }), encoding="utf-8-sig")
        architecture = drafts / "architecture.md"
        architecture.write_text("One service.", encoding="utf-8")
        generation = self.run_cli("project", self.workspace)["generation"]
        saved = self.run_cli("save", self.workspace, "--analysis", analysis, "--manifest", manifest,
                             "--architecture", architecture, "--expected-generation", generation)
        report = Path(saved["report"])
        markdown = Path(saved["markdown"])
        self.assertEqual(report.suffix, ".html")
        self.assertEqual(markdown, report.with_suffix(".md"))
        self.assertIn(source.as_uri(), report.read_text(encoding="utf-8"))
        contents = markdown.read_text(encoding="utf-8")
        for value in ("Reservation API", "Reservation limit", "Reserve twenty seats.", "L1",
                      "MAX_SEATS = 12", "Excerpt verified"):
            self.assertIn(value, contents)
        project = self.run_cli("project", self.workspace)
        self.assertEqual(set(project["reports"]), {str(report), str(markdown)})
        self.assertEqual(project["history"], [str(markdown)])
        self.assertEqual(list(self.workspace.iterdir()), [source])

    def test_bad_manifest_is_a_structured_error(self):
        broken = self.scratch / "bad.json"
        broken.write_text("{bad", encoding="utf-8")
        self.assertIn("error", self.run_cli("verify", broken, status=2))

    def test_unusual_identifier_preserves_per_item_errors(self):
        path = self.scratch / "odd.json"
        path.write_text(json.dumps({"evidence": [{"id": chr(0xD800)}]}), encoding="utf-8")
        result = self.run_cli("verify", path, status=1)
        self.assertEqual(result["results"][0]["status"], "unverified")
