"""Exercise the saved HTML as an offline report with independently verified evidence."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "skills" / "spec-impact"


class ReportPage(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.elements = []
        self.words = []
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.words.append(data)


class HtmlReportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.scratch = Path(temporary.name)
        self.workspace = self.scratch / "reader"
        self.workspace.mkdir()
        self.source = self.workspace / "timeout.py"
        self.quote = 'timeout = 10  # </script><img src="https://example.invalid/pixel">'
        self.source.write_text(self.quote + "\n", encoding="utf-8")
        self.note = self.scratch / "revision.txt"
        self.note.write_bytes(b"Allow 20 seconds.\n")
        self.manifest = {
            "roots": {"reader": "reader"},
            "sources": {"revised": "revision.txt"},
            "evidence": [
                {"id": "setting", "kind": "code", "root": "reader", "path": "timeout.py",
                 "start": 1, "end": 1, "quote": self.quote},
                {"id": "policy", "kind": "document", "source": "revised",
                 "sha256": sha256(self.note.read_bytes()).hexdigest(),
                 "locator": {"start": 1, "end": 1}, "quote": "Allow 20 seconds."},
            ],
        }
        self.analysis = {
            "language": "en", "title": "Reader timeout", "summary": "Extend the reading window.",
            "request": "Double the reading window.", "baseline": "Local reader snapshot.",
            "coverage": "Inspected the active worker timeout.",
            "findings": [{
                "id": "worker", "title": "Reader worker", "kind": "change",
                "summary": "Increase the timeout.", "reason": "The worker currently stops early.",
                "check": "Check behavior across the new time boundary.", "evidence": ["setting"],
            }],
            "diagram": {
                "lanes": [{"id": "reader", "label": "Reading"}],
                "nodes": [{"id": "timer", "lane": "reader", "column": 0,
                           "label": "Timer", "finding": "worker"}],
                "edges": [],
            },
        }

    def cli(self, *arguments, status=0):
        completed = subprocess.run(
            [sys.executable, "-B", str(SKILL / "scripts/spec_impact.py"), *map(str, arguments)],
            cwd=self.scratch, env={**os.environ, "SPEC_IMPACT_HOME": str(self.scratch / "history")},
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(completed.returncode, status, completed.stderr + completed.stdout)
        return json.loads(completed.stderr if status else completed.stdout)

    def save(self, *options, status=0):
        model = self.scratch / "analysis.json"
        evidence = self.scratch / "manifest.json"
        arch = self.scratch / "arch.md"
        model.write_text(json.dumps(self.analysis), encoding="utf-8")
        evidence.write_text(json.dumps(self.manifest), encoding="utf-8")
        arch.write_text("The reader owns the timeout.", encoding="utf-8")
        info = self.cli("project", self.workspace)
        return self.cli("save", self.workspace, "--analysis", model, "--manifest", evidence,
                        "--architecture", arch, "--expected-generation", info["generation"],
                        *options, status=status)

    def test_publishes_a_linked_offline_report_and_embeds_exact_source_text(self):
        self.analysis["findings"][0]["edit_lines"] = {"setting": [1]}
        result = self.save()
        report = Path(result["report"])
        self.assertEqual(report.suffix, ".html")
        html = report.read_text(encoding="utf-8")
        page = ReportPage(html)
        ids = [attrs["id"] for _, attrs in page.elements if "id" in attrs]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn(("a", "#finding-worker"),
                      [(tag, attrs.get("href")) for tag, attrs in page.elements])
        self.assertIn("finding-worker", ids)
        self.assertIn("svg", [tag for tag, _ in page.elements])
        header = html.split('<div class="sectionhead">', 1)[1].split("</div>", 1)[0]
        markdown = Path(result["markdown"])
        markdown_links = [attrs for tag, attrs in page.elements
                          if tag == "a" and attrs.get("href") == markdown.name]
        self.assertEqual(len(markdown_links), 1)
        self.assertIn(f'href="{markdown.name}"', header)
        self.assertIn("View full evidence", header)
        self.assertEqual(report.parent / markdown_links[0]["href"], markdown)
        self.assertNotIn("evidence_html", result)
        raw_text = "".join(page.words)
        for expected in (self.quote, "Allow 20 seconds.", "Reader worker", self.analysis["coverage"],
                         self.analysis["findings"][0]["check"], self.note.name, self.source.name):
            self.assertIn(expected, raw_text)
        code = html.split('data-evidence="setting"', 1)[1].split("</figure>", 1)[0]
        caption, excerpt = code.split('<details class="code-excerpt">', 1)
        self.assertNotIn("timeout.py · L1", caption)
        summary, snippet = excerpt.split("</summary>", 1)
        self.assertIn("Excerpt verified", summary)
        self.assertNotIn("timeout.py · L1", summary)
        self.assertIn("timeout.py · L1", snippet)
        self.assertIn("<pre><code>", snippet)
        document = html.split('data-evidence="policy"', 1)[1].split("</figure>", 1)[0]
        self.assertIn("<blockquote>Allow 20 seconds.</blockquote>", document)
        self.assertIn("revision.txt · L1", document)
        self.assertNotIn("SHA-256", document)
        for tag, attrs in page.elements:
            if tag in ("script", "img", "iframe", "link"):
                self.assertFalse(attrs.get("src") or attrs.get("href"), attrs)
        self.assertIn(str(report), self.cli("project", self.workspace)["reports"])
        self.assertEqual(list(self.workspace.iterdir()), [self.source])

    def test_shows_the_original_request_once_and_preserves_its_citation(self):
        self.analysis["request"] = "Allow\n20 seconds."
        saved = self.save()
        html = Path(saved["report"]).read_text(encoding="utf-8")
        markdown = Path(saved["markdown"]).read_text(encoding="utf-8")
        visible_text = " ".join("".join(ReportPage(html).words).split())
        self.assertEqual(visible_text.count("Allow 20 seconds."), 1)
        citation = html.split('data-evidence="policy"', 1)[1].split("</figure>", 1)[0]
        self.assertIn("revision.txt · L1", citation)
        self.assertIn("Excerpt verified", citation)
        self.assertIn('~~~\nAllow 20 seconds.\n~~~', markdown)
        self.assertIn(self.manifest["evidence"][1]["sha256"], markdown)
        self.assertIn('{"start": 1, "end": 1}', markdown)

    def test_save_returns_mismatch_and_publishes_only_the_revised_analysis(self):
        self.analysis["findings"][0]["edit_lines"] = {"setting": [1]}
        self.source.write_text("# Reader settings\ntimeout = 15\n", encoding="utf-8")
        before = self.cli("project", self.workspace)
        stale = self.save(status=1)
        mismatch, = stale["results"]
        self.assertEqual(mismatch["id"], "setting")
        self.assertIn("quote does not match", mismatch["reason"])
        self.assertEqual(self.cli("project", self.workspace), before)

        self.manifest["evidence"][0].update(start=2, end=2, quote="timeout = 15")
        self.analysis["findings"][0].update(reason="The current timeout is 15 seconds.",
                                            edit_lines={"setting": [2]})
        result = self.save()
        for report in (result["report"], result["markdown"]):
            output = Path(report).read_text(encoding="utf-8")
            self.assertIn("The current timeout is 15 seconds.", output)
            self.assertIn("timeout = 15", output)
            self.assertIn("L2", output)
            self.assertNotIn("Reassessment required", output)

    def test_unresolved_edit_requires_reassessment_but_stale_support_does_not(self):
        self.analysis["language"] = "ko"
        self.analysis["findings"][0].update(
            reason="최신 코드에서 설정을 찾을 수 없습니다.", edit_lines={"setting": [1]})
        self.analysis["findings"].append({
            "id": "other", "title": "다른 경로", "kind": "change", "summary": "별도 설정 수정",
            "reason": "별도 설정을 사용합니다.", "check": "별도 설정의 동작을 확인합니다.",
            "evidence": ["other-setting", "setting"], "edit_lines": {"other-setting": [1]},
        })
        self.analysis["diagram"]["nodes"].append({
            "id": "other", "lane": "reader", "column": 1, "label": "다른 경로", "finding": "other",
        })
        (self.workspace / "other.py").write_text("other_timeout = 10\n", encoding="utf-8")
        self.manifest["evidence"].append({
            "id": "other-setting", "kind": "code", "root": "reader", "path": "other.py",
            "start": 1, "end": 1, "quote": "other_timeout = 10",
        })
        self.source.write_text("use_runtime_settings()\n", encoding="utf-8")
        result = self.save("--allow-unverified", "setting")
        html = Path(result["report"]).read_text(encoding="utf-8")
        page = ReportPage(html)
        self.assertIn("전체 근거 보기", "".join(page.words))
        self.assertIn("원문 미검증 · 1", "".join(page.words))
        self.assertNotIn('data-evidence="setting"', html)
        self.assertIn('data-evidence="other-setting"', html)
        markdown = Path(result["markdown"]).read_text(encoding="utf-8")
        self.assertIn("원문 미검증 · quote does not match", markdown)
        for report in (html, markdown):
            self.assertEqual(report.count("판단 재확인 필요"), 1)
            self.assertIn("reader/timeout.py · L1", report)
        self.assertFalse(any(attrs.get("href", "").endswith("/timeout.py")
                             for _, attrs in page.elements))

        # An acknowledgement for the first mismatch cannot waive a new one.
        self.note.write_text("Allow 30 seconds.\n", encoding="utf-8")
        before = self.cli("project", self.workspace)
        stale = self.save("--allow-unverified", "setting", status=1)
        self.assertEqual([item["id"] for item in stale["results"]], ["policy"])
        self.assertEqual(self.cli("project", self.workspace), before)

    def test_marks_unconfirmed_behavior_even_without_selected_edit_lines(self):
        reason = "The active timeout is selected by deployment configuration we could not read."
        self.analysis["findings"][0].update(kind="verify", recheck_reason=reason)
        self.source.write_text("use_runtime_settings()\n", encoding="utf-8")
        result = self.save("--allow-unverified", "setting")
        for report in (result["report"], result["markdown"]):
            output = Path(report).read_text(encoding="utf-8")
            self.assertIn("Reassessment required", output)
            self.assertIn(reason, output)

    def test_html_shows_only_edit_lines_and_markdown_keeps_all_code_evidence(self):
        excerpt = f"worker = Reader()\n{self.quote}\nworker.start()\nworker.track_timeout()"
        self.source.write_text(excerpt + "\nworker.close()\n", encoding="utf-8")
        self.manifest["evidence"][0].update(end=4, quote=excerpt)
        self.manifest["evidence"].append({
            "id": "shutdown", "kind": "code", "root": "reader", "path": "timeout.py",
            "start": 5, "end": 5, "quote": "worker.close()",
        })
        edit = self.analysis["findings"][0]
        verification = {**edit, "id": "existing", "kind": "verify", "title": "Existing reader"}
        self.analysis["findings"].append(verification)
        self.analysis["diagram"]["nodes"].append({
            "id": "existing", "lane": "reader", "column": 1, "label": "Existing reader",
            "finding": "existing",
        })
        edit["edit_lines"] = {"setting": [2, 4]}
        result = self.save()
        html = Path(result["report"]).read_text(encoding="utf-8")
        editable, context = html.split('id="finding-existing"')
        self.assertEqual(editable.count('class="line edit-line"'), 2)
        self.assertIn("timeout.py · L2, L4", editable)
        self.assertNotIn('class="code-excerpt"', context)
        markdown = Path(result["markdown"]).read_text(encoding="utf-8")
        self.assertIn("worker.track_timeout()", html)
        for text in ("worker = Reader()", "worker.start()", "worker.close()"):
            self.assertNotIn(text, html)
            self.assertIn(text, markdown)
        self.assertIn('**Lines to edit**\n\n- setting · L2, L4', markdown)

    def test_links_to_the_matching_finding_in_a_companion_evidence_report(self):
        change = self.analysis["findings"][0]
        change["edit_lines"] = {"setting": [1]}
        verify = {**change, "id": "consumer", "kind": "verify", "title": "Worker consumer",
                  "evidence": ["setting", "policy"]}
        del verify["edit_lines"]
        self.analysis["findings"].append(verify)
        self.analysis["diagram"]["nodes"].append({
            "id": "consumer", "lane": "reader", "column": 1,
            "label": "Consumer", "finding": "consumer",
        })

        result = self.save()
        report = Path(result["report"])
        markdown = Path(result["markdown"])
        evidence = Path(result["evidence_html"])
        html = report.read_text(encoding="utf-8")
        filters = [(attrs["data-filter"], attrs["aria-pressed"]) for tag, attrs in ReportPage(html).elements
                   if tag == "button" and "data-filter" in attrs]
        self.assertEqual(filters, [("all", "true"), ("change", "false"), ("verify", "false")])
        self.assertIn("All<b>2</b>", html)
        change_markup, verify_markup = html.split('id="finding-consumer"', 1)
        self.assertIn(f'href="{markdown.name}"', change_markup)
        self.assertNotIn(f'{evidence.name}#', change_markup)
        self.assertIn(f'href="{evidence.name}#evidence-consumer"', verify_markup)
        self.assertNotIn("Allow 20 seconds.", html)

        page = ReportPage(evidence.read_text(encoding="utf-8"))
        ids = [attrs["id"] for _, attrs in page.elements if "id" in attrs]
        self.assertEqual(ids.count("evidence-consumer"), 1)
        self.assertIn(f'href="{report.name}"', evidence.read_text(encoding="utf-8"))
        self.assertFalse(any(tag == "img" for tag, _ in page.elements))
        block = evidence.read_text(encoding="utf-8").split('id="evidence-consumer"', 1)[1].split("</section>", 1)[0]
        words = "".join(ReportPage(block).words)
        for expected in ("Worker consumer", "Allow 20 seconds.", "reader/timeout.py · L1", self.quote):
            self.assertIn(expected, words)
        code = block.split('data-evidence="setting"', 1)[1].split("</figure>", 1)[0]
        metadata, disclosure = code.split('<details class="code-excerpt">', 1)
        summary, excerpt = disclosure.split("</summary>", 1)
        self.assertIn("reader/timeout.py · L1", metadata)
        self.assertIn("Excerpt verified", metadata)
        self.assertIn("Show code", summary)
        self.assertIn("Hide code", summary)
        self.assertTrue(excerpt.startswith("<pre><code>"))
        self.assertTrue(excerpt.endswith("</code></pre></details>"))
        policy = block.split('data-evidence="policy"', 1)[1].split("</figure>", 1)[0]
        self.assertIn("<blockquote>Allow 20 seconds.</blockquote>", policy)
        self.assertNotIn("<details", policy)
        self.assertEqual(set(result["reports"]), {str(report), str(markdown), str(evidence)})
        self.assertEqual(result["history"], [str(markdown)])

    def test_new_code_finding_has_insertion_instructions_without_a_snippet(self):
        self.analysis["findings"][0]["summary"] = "Add the new watchdog after the reader starts."
        result = self.save()
        html = Path(result["report"]).read_text(encoding="utf-8")
        self.assertIn("Add the new watchdog after the reader starts.", html)
        self.assertNotIn('class="code-excerpt"', html)
        self.assertIn(self.quote, Path(result["markdown"]).read_text(encoding="utf-8"))

    def test_excludes_text_and_markdown_even_when_markdown_was_cited_as_code(self):
        notes = self.workspace / "notes.MD"
        notes.write_text("Record the rollout decision.\n", encoding="utf-8")
        self.manifest["evidence"].append({
            "id": "notes", "kind": "code", "root": "reader", "path": notes.name,
            "start": 1, "end": 1, "quote": "Record the rollout decision.",
        })
        finding = self.analysis["findings"][0]
        finding["evidence"].extend(["policy", "notes"])
        finding["edit_lines"] = {"setting": [1], "notes": [1]}

        result = self.save()
        html = Path(result["report"]).read_text(encoding="utf-8")
        history = Path(result["markdown"]).read_text(encoding="utf-8")
        self.assertEqual(html.count('<details class="code-excerpt">'), 1)
        for text in ("Allow 20 seconds.", "Record the rollout decision.", "notes.MD"):
            self.assertNotIn(text, html)
            self.assertIn(text, history)

    def test_rejects_edit_lines_outside_the_cited_range(self):
        self.analysis["findings"][0]["edit_lines"] = {"setting": [2]}
        result = self.save(status=2)
        self.assertIn("inside the cited range", result["error"])
        self.assertEqual(self.cli("project", self.workspace)["reports"], [])

    def test_change_work_types_appear_beside_the_title_and_in_history(self):
        edit = self.analysis["findings"][0]
        verification = {**edit, "id": "existing", "kind": "verify", "title": "Existing reader"}
        self.analysis["findings"].append(verification)
        self.analysis["diagram"]["nodes"].append({
            "id": "existing", "lane": "reader", "column": 1, "label": "Existing reader",
            "finding": "existing",
        })
        edit["work_types"] = ["비즈니스 로직 수정", "Change <timeout> config"]

        result = self.save()
        html = Path(result["report"]).read_text(encoding="utf-8")
        self.assertIn(
            '<span class="finding-title"><strong>Reader worker</strong>'
            '<span class="work-type">비즈니스 로직 수정</span>'
            '<span class="work-type">Change &lt;timeout&gt; config</span></span>',
            html,
        )
        self.assertIn('<strong>Existing reader</strong><span>', html)
        self.assertEqual(html.count('<span class="work-type">'), 2)
        history = Path(result["markdown"]).read_text(encoding="utf-8")
        self.assertIn("### Reader worker · Change required · 비즈니스 로직 수정 · Change &lt;timeout&gt; config", history)
        self.assertIn("### Existing reader · Verification only\n", history)

    def test_unknown_finding_evidence_does_not_publish_or_advance_generation(self):
        self.analysis["findings"][0]["evidence"] = ["absent"]
        before = self.cli("project", self.workspace)
        self.assertIn("error", self.save(status=2))
        self.assertEqual(before, self.cli("project", self.workspace))

    def test_diagram_cannot_silently_omit_a_known_affected_component(self):
        del self.analysis["diagram"]["nodes"][0]["finding"]
        self.assertIn("worker", self.save(status=2)["error"])
        self.assertEqual(self.cli("project", self.workspace)["reports"], [])

    def test_original_and_revised_excel_cells_retain_edition_and_locator(self):
        from openpyxl import Workbook

        citations = []
        for edition, row, seconds in (("original", 2, 10), ("revised", 4, 20)):
            book = Workbook()
            sheet = book.active
            sheet.title = "Limits"
            sheet.cell(row, 1, "Timeout")
            sheet.cell(row, 2, seconds)
            file = self.scratch / f"{edition}.xlsx"
            book.save(file)
            book.close()
            extracted = self.cli("extract", file)
            passage, = extracted["passages"]
            source = f"{edition}-workbook"
            self.manifest["sources"][source] = file.name
            citations.append({"id": edition, "kind": "document", "source": source,
                              "sha256": extracted["sha256"], "locator": passage["locator"],
                              "quote": passage["text"]})
        self.manifest["evidence"].extend(citations)
        self.analysis["findings"][0]["evidence"].extend(["original", "revised"])
        saved = self.save()
        html = Path(saved["report"]).read_text(encoding="utf-8")
        evidence_html = Path(saved["evidence_html"]).read_text(encoding="utf-8")
        markdown = Path(saved["markdown"]).read_text(encoding="utf-8")
        for citation, cell_range in zip(citations, ("A2:B2", "A4:B4"), strict=True):
            filename = self.manifest["sources"][citation["source"]]
            for item in (citation["sha256"], cell_range, filename):
                self.assertNotIn(item, html)
                self.assertIn(item, markdown)
            self.assertIn(f"{filename} · Sheet Limits · {cell_range}", evidence_html)
            self.assertNotIn(citation["sha256"], evidence_html)
            self.assertNotIn('"range":', evidence_html)
            block = markdown.split(f"### {citation['id']}\n", 1)[1].split("\n### ", 1)[0]
            self.assertIn("Excerpt verified", block)

    def test_unavailable_sources_keep_the_limitation_without_inventing_a_graph(self):
        self.analysis["findings"] = []
        self.analysis["diagram"] = {"lanes": [], "nodes": [], "edges": []}
        self.manifest = {"evidence": []}
        self.assertIn("error", self.save(status=2))
        self.analysis["limitations"] = ["No readable source was provided."]
        path = Path(self.save()["report"])
        page = ReportPage(path.read_text(encoding="utf-8"))
        self.assertIn(self.analysis["limitations"][0], "".join(page.words))
        self.assertNotIn("svg", [tag for tag, _ in page.elements])
