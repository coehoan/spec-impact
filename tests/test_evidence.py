import os
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/spec-impact/scripts"))
import documents
from evidence import verify_manifest


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.root = self.base / "repository"
        self.root.mkdir()
        self.source = self.root / "service.py"
        self.source.write_bytes(b"\xef\xbb\xbffirst\r\n    second  \r\nthird\r\n")

    def code(self, **changes):
        return {
            "id": "code-1",
            "kind": "code",
            "root": "api",
            "path": "service.py",
            "start": 1,
            "end": 2,
            "quote": "first\n    second  ",
            **changes,
        }

    def verify(self, items, roots=None):
        return verify_manifest(
            {"roots": {"api": "repository"} if roots is None else roots, "evidence": items},
            self.base,
        )

    def test_verifies_exact_lines_with_bom_and_normalized_endings(self):
        for root in ("repository", str(self.root)):
            with self.subTest(root=root):
                result = self.verify(
                    [self.code(quote="first\r\n    second  \r\n")], {"api": root}
                )
                self.assertTrue(result["verified"])
                self.assertEqual(result["results"][0]["status"], "verified")

    def test_rejects_stale_or_whitespace_changed_excerpt(self):
        for quote in ("first\n    outdated  ", "first\n    second"):
            with self.subTest(quote=quote):
                self.assertFalse(self.verify([self.code(quote=quote)])["verified"])

    def test_rejects_invalid_paths_ranges_and_unknown_roots(self):
        (self.base / "outside.py").write_text("first\n    second  ", encoding="utf-8")
        for changes in (
            {"path": "../outside.py"},
            {"path": str(self.source)},
            {"path": "missing.py"},
            {"root": "unknown"},
            {"start": 0},
            {"start": True},
            {"start": 2, "end": 1},
            {"end": 4},
        ):
            with self.subTest(changes=changes):
                entry = self.verify([self.code(**changes)])["results"][0]
                self.assertEqual(entry["status"], "unverified")
                self.assertTrue(entry["reason"])

    def test_rejects_symlink_that_resolves_outside_root(self):
        outside = self.base / "outside.py"
        outside.write_bytes(self.source.read_bytes())
        link = self.root / "symlink.py"
        try:
            link.symlink_to(outside)
        except OSError:
            if os.name != "nt":
                raise
            junction = self.root / "junction"
            subprocess.run(
                ["cmd.exe", "/c", "mklink", "/J", str(junction), str(self.base)],
                check=True,
                capture_output=True,
            )
            try:
                self.assertFalse(
                    self.verify([self.code(path="junction/outside.py")])["verified"]
                )
            finally:
                junction.rmdir()
        else:
            self.assertFalse(self.verify([self.code(path=link.name)])["verified"])

    def test_reports_each_invalid_item_without_losing_valid_results(self):
        outcome = self.verify([self.code(), {"id": "bad", "kind": "unknown"}, 5])
        self.assertFalse(outcome["verified"])
        self.assertEqual(
            [entry["status"] for entry in outcome["results"]],
            ["verified", "unverified", "unverified"],
        )

    def test_rejects_every_occurrence_of_a_duplicate_id(self):
        result = self.verify([self.code(), self.code()])
        self.assertFalse(result["verified"])
        self.assertEqual(
            [entry["status"] for entry in result["results"]],
            ["unverified", "unverified"],
        )

    def test_document_cache_is_scoped_to_one_manifest_and_checks_each_fingerprint(self):
        path = self.base / "policy.txt"
        original = b"policy excerpt"
        path.write_bytes(original)
        doc = {
            "id": "doc-1",
            "kind": "document",
            "source": "policy",
            "sha256": sha256(original).hexdigest(),
            "locator": {"start": 1, "end": 1},
            "quote": "policy excerpt",
        }
        manifest = {
            "roots": {"api": "repository"},
            "sources": {"policy": "policy.txt", "alias": "./policy.txt"},
            "evidence": [
                {**doc, "id": "stale-first", "sha256": "a" * 64},
                doc,
                {**doc, "id": "doc-2", "source": "alias"},
                {**doc, "id": "stale-last", "sha256": "b" * 64},
                self.code(),
            ],
        }
        with patch.object(Path, "read_bytes", autospec=True, side_effect=Path.read_bytes) as read:
            with patch.object(documents, "_extract_bytes", wraps=documents._extract_bytes) as parse:
                result = verify_manifest(manifest, self.base)
        self.assertFalse(result["verified"])
        self.assertEqual(
            [item["status"] for item in result["results"]],
            ["unverified", "verified", "verified", "unverified", "verified"],
        )
        read.assert_called_once_with(path.resolve())
        parse.assert_called_once()
        self.assertIn("fingerprint", result["results"][0]["reason"])
        self.assertIn("fingerprint", result["results"][3]["reason"])

        path.write_bytes(b"edited policy excerpt")
        result = verify_manifest(manifest, self.base)
        self.assertIn("fingerprint", result["results"][1]["reason"])

    def test_rejects_empty_or_malformed_manifest(self):
        for manifest in ([], {}, {"evidence": []}, {"evidence": "code-1"}):
            with self.subTest(manifest=manifest):
                result = verify_manifest(manifest, self.base)
                self.assertFalse(result["verified"])
                self.assertTrue(result["results"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
