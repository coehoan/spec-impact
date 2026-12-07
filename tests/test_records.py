import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/spec-impact/scripts"))


class RecordTests(unittest.TestCase):
    def setUp(self):
        from records import project_info, save_record

        self.project_info = project_info
        self.save_record = save_record
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.base = Path(temp)
        self.workspace = self.base / "one" / "workspace"
        self.workspace.mkdir(parents=True)
        self.report = self.workspace / "report.md"
        self.report.write_bytes(b"# First report\r\n")
        self.architecture = self.workspace / "draft.md"
        self.architecture.write_bytes(b"# Architecture\n")
        self.records_home = self.base / "records"
        self.enterContext(patch.dict(os.environ, {"SPEC_IMPACT_HOME": str(self.records_home)}))

    def test_canonical_workspace_identity(self):
        other = self.base / "two" / self.workspace.name
        other.mkdir(parents=True)
        baseline = self.project_info(self.workspace)
        self.assertEqual(self.project_info(self.workspace / ".." / self.workspace.name), baseline)
        self.assertNotEqual(self.project_info(other)["directory"], baseline["directory"])
        self.assertEqual(Path(baseline["directory"]).parent, self.records_home / "projects")
        self.assertTrue(Path(baseline["directory"]).name.startswith("workspace-"))
        self.assertIsNone(baseline["architecture"])
        self.assertEqual(baseline["reports"], [])
        self.assertFalse(self.records_home.exists())

    @unittest.skipUnless(os.name == "nt", "Windows path aliases")
    def test_windows_case_alias(self):
        self.assertEqual(self.project_info(Path(str(self.workspace).upper())),
                         self.project_info(self.workspace))

    def test_sequential_saves_preserve_both_reports(self):
        original = self.project_info(self.workspace)
        first = self.save_record(self.workspace, self.report, self.architecture, original["generation"])
        self.report.write_text("# Second report\n", encoding="utf-8")
        self.architecture.write_text("# Updated architecture\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "generation"):
            self.save_record(self.workspace, self.report, self.architecture, original["generation"])
        second = self.save_record(self.workspace, self.report, self.architecture, first["generation"])
        self.assertNotEqual(first["generation"], second["generation"])
        self.assertEqual(set(second["reports"]), {first["report"], second["report"]})
        self.assertEqual(Path(first["report"]).read_bytes(), b"# First report\r\n")
        self.assertEqual(Path(second["report"]).read_text(encoding="utf-8"), "# Second report\n")
        self.assertEqual(Path(second["architecture"]).read_text(encoding="utf-8"),
                         "# Updated architecture\n")

    def test_concurrent_saves_reject_stale_generation(self):
        baseline = self.project_info(self.workspace)
        scripts = Path(sys.path[0])
        code = """
from pathlib import Path
import sys
from records import save_record
try:
    save_record(*(Path(value) for value in sys.argv[1:4]), sys.argv[4])
except ValueError as error:
    print(error)
    sys.exit(3)
"""
        args = [sys.executable, "-B", "-c", code, str(self.workspace), str(self.report),
                str(self.architecture), baseline["generation"]]
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(
                lambda _: subprocess.run(args, cwd=scripts, capture_output=True, timeout=15),
                range(2),
            ))
        self.assertEqual(sorted(outcome.returncode for outcome in outcomes), [0, 3],
                         [outcome.stderr for outcome in outcomes])
        self.assertEqual(len(self.project_info(self.workspace)["reports"]), 1)

    def test_process_death_replays_all_outputs_and_architecture(self):
        baseline = self.project_info(self.workspace)
        code = """
import os
from pathlib import Path
import sys
import records

replace = os.replace
def exit_after_publication(source, target):
    replace(source, target)
    if Path(target).suffix == ".md" and Path(target).parent.name == "reports":
        os._exit(19)
os.replace = exit_after_publication
workspace, report, architecture = (Path(value) for value in sys.argv[1:4])
records.publish_reports(workspace, architecture, sys.argv[4],
                        markdown=report.read_bytes().decode("utf-8"),
                        html="<!doctype html><title>Report</title>",
                        evidence_html="<!doctype html><title>Evidence</title>")
"""
        outcome = subprocess.run(
            [sys.executable, "-B", "-c", code, str(self.workspace), str(self.report),
             str(self.architecture), baseline["generation"]],
            cwd=sys.path[0], capture_output=True, timeout=15,
        )
        self.assertEqual(outcome.returncode, 19, outcome.stderr)
        directory = Path(baseline["directory"])
        self.assertEqual([path.suffix for path in (directory / "reports").iterdir()], [".md"])
        resumed = self.project_info(self.workspace)
        self.assertNotEqual(resumed["generation"], baseline["generation"])
        markdown, = map(Path, resumed["history"])
        html = markdown.with_suffix(".html")
        evidence = markdown.with_name(f"{markdown.stem}-evidence.html")
        self.assertEqual(set(resumed["reports"]), {str(markdown), str(html), str(evidence)})
        self.assertEqual(markdown.read_bytes(), self.report.read_bytes())
        self.assertEqual(html.read_text(encoding="utf-8"), "<!doctype html><title>Report</title>")
        self.assertEqual(evidence.read_text(encoding="utf-8"), "<!doctype html><title>Evidence</title>")
        self.assertEqual(Path(resumed["architecture"]).read_bytes(), self.architecture.read_bytes())
        self.assertEqual(self.project_info(self.workspace), resumed)

    def test_recovers_html_into_legacy_history_and_rejects_stale_save(self):
        baseline = self.project_info(self.workspace)
        legacy = self.save_record(self.workspace, self.report, self.architecture, baseline["generation"])
        directory = Path(legacy["directory"])
        pending = {
            "report_name": "20991231T235959000000Z-" + "1" * 32 + ".html",
            "report": "<!doctype html><title>Impact</title>",
            "architecture": "# Updated after analysis",
        }
        (directory / ".pending").write_text(json.dumps(pending), encoding="utf-8")
        # An older writer also triggers recovery before its generation check.
        with self.assertRaisesRegex(ValueError, "generation"):
            self.save_record(self.workspace, self.report, self.architecture, legacy["generation"])
        snapshot = self.project_info(self.workspace)
        html = directory / "reports" / pending["report_name"]
        self.assertEqual(snapshot["reports"], [str(html), legacy["report"]])
        self.assertEqual(snapshot["history"], [str(html), legacy["report"]])
        self.assertEqual(html.read_text(encoding="utf-8"), pending["report"])
        self.assertEqual(Path(snapshot["architecture"]).read_text(encoding="utf-8"),
                         pending["architecture"])
        self.assertEqual(Path(legacy["report"]).read_bytes(), self.report.read_bytes())
        self.assertFalse((directory / ".pending").exists())

    def test_saves_from_scratch_without_changing_workspace(self):
        outside = self.base / "scratch.md"
        outside.write_bytes(b"# Report from scratch")
        baseline = self.project_info(self.workspace)
        self.save_record(self.workspace, outside, outside, baseline["generation"])
        self.assertEqual(set(self.workspace.iterdir()), {self.report, self.architecture})

    def test_rejects_invalid_workspace_or_drafts_before_publishing(self):
        with self.assertRaises(ValueError):
            self.project_info(self.workspace / "missing")
        baseline = self.project_info(self.workspace)
        outside = self.base / "missing-report.md"
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.save_record(self.workspace, outside, self.architecture, baseline["generation"])
        self.report.write_bytes(b"  \r\n")
        with self.assertRaisesRegex(ValueError, "empty"):
            self.save_record(self.workspace, self.report, self.architecture, baseline["generation"])
        self.assertEqual(self.project_info(self.workspace), baseline)
        self.assertFalse(self.records_home.exists())
