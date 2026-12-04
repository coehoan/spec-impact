from base64 import b64decode
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
import sys
import tempfile
import unittest

from docx import Document
from openpyxl import Workbook
from openpyxl.chart import BarChart
from openpyxl.comments import Comment
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches
from pypdf import PdfWriter
from pypdf.annotations import Text
from pypdf.generic import DictionaryObject, DecodedStreamObject, NameObject

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/spec-impact/scripts"))
from documents import extract_document, verify_document


POLICY = "Standard shipping is free for orders of KRW 50,000 or more."


class DocumentEvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def check_quote(self, path, locator, quote=POLICY):
        extracted = extract_document(path)
        self.assertTrue(extracted["sha256"])
        self.assertIn(locator, [p["locator"] for p in extracted["passages"]])
        verify_document(path, extracted["sha256"], locator, quote)
        return extracted

    def test_pdf_pages_and_unreadable_page(self):
        path = self.root / "policy.pdf"
        writer = PdfWriter()
        page = writer.add_blank_page(300, 300)
        fonts = DictionaryObject({
            NameObject("/F1"): DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            })
        })
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 20 200 Td ({POLICY}) Tj ET".encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(stream)
        writer.add_blank_page(300, 300)
        writer.add_annotation(0, Text(rect=(20, 20, 60, 60), text="Omitted reviewer note"))
        writer.write(path)

        result = self.check_quote(path, {"page": 1})
        self.assertTrue(any("Page 1" in message and "annotations" in message
                            for message in result["limitations"]))
        self.assertTrue(any("Page 2" in message for message in result["limitations"]))
        with self.assertRaisesRegex(ValueError, "locator"):
            verify_document(path, result["sha256"], {"page": 2}, POLICY)

    def test_encrypted_pdf_requires_decrypted_copy(self):
        path = self.root / "encrypted.pdf"
        writer = PdfWriter()
        writer.add_blank_page(300, 300)
        writer.encrypt("test-password")
        writer.write(path)
        result = extract_document(path)
        self.assertEqual(result["passages"], [])
        self.assertTrue(any("Encrypted PDF" in message for message in result["limitations"]))

    def test_sparse_sheet_ranges_and_similar_wrong_location(self):
        path = self.root / "policy.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Shipping policy"
        sheet["C12"] = "Rule"
        sheet["D12"] = POLICY
        sheet["D13"] = POLICY.replace("Standard", "Express")
        sheet["XFD1048576"] = "Far corner"
        sheet["A1"].comment = Comment("Omitted cell note", "Reviewer")
        chart_sheet = workbook.create_chartsheet("Charts")
        chart_sheet.add_chart(BarChart())
        workbook.save(path)

        correct = {"sheet": sheet.title, "range": "C12:D12"}
        result = self.check_quote(path, correct)
        self.assertEqual(len(result["passages"]), 3)
        self.assertTrue(any("cell comments" in message for message in result["limitations"]))
        self.assertTrue(any("Charts" in message and "Chart" in message
                            for message in result["limitations"]))
        with self.assertRaisesRegex(ValueError, "quote"):
            verify_document(path, result["sha256"], {"sheet": sheet.title, "range": "D13"}, POLICY)

    def test_slide_text_and_table_cell(self):
        path = self.root / "policy.pptx"
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.shapes.add_textbox(0, 0, Inches(4), Inches(1)).text = POLICY
        table = slide.shapes.add_table(1, 1, 0, Inches(1), Inches(4), Inches(1)).table
        table.cell(0, 0).text = "Standard shipping"
        group = slide.shapes.add_group_shape()
        group.shapes.add_textbox(0, 0, Inches(4), Inches(1)).text = "Grouped text"
        image = b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwM"
            "CAO+jPxoAAAAASUVORK5CYII="
        )
        slide.shapes.add_picture(BytesIO(image), 0, Inches(2))
        presentation.save(path)

        result = self.check_quote(path, {"slide": 1, "shape": 1})
        self.assertTrue(any("image" in message for message in result["limitations"]))
        self.check_quote(path, {"slide": 1, "group": [3], "shape": 1}, "Grouped text")
        self.check_quote(path, {"slide": 1, "shape": 2, "row": 1, "column": 1}, "Standard shipping")

    def test_default_solid_theme_background_has_no_image_warning(self):
        path = self.root / "plain.pptx"
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = POLICY
        presentation.save(path)

        result = self.check_quote(path, {"slide": 1, "shape": 1})
        self.assertEqual(result["limitations"], [])

    def test_selected_theme_picture_and_solid_slide_override(self):
        path = self.root / "theme-picture.pptx"
        presentation = Presentation()
        layout = presentation.slide_layouts[5]
        slide = presentation.slides.add_slide(layout)
        slide.shapes.title.text = POLICY
        override = presentation.slides.add_slide(layout)
        override.shapes.title.text = POLICY
        override.background.fill.solid()

        image = b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwM"
            "CAO+jPxoAAAAASUVORK5CYII="
        )
        image_part, _ = slide.part.get_or_add_image_part(BytesIO(image))
        theme_part = layout.slide_master.part.part_related_by(RT.THEME)
        image_id = theme_part.relate_to(image_part, RT.IMAGE)
        theme = ElementTree.fromstring(theme_part.blob)
        fills = theme.find(f".//{qn('a:fmtScheme')}/{qn('a:bgFillStyleLst')}")
        del fills[0]
        picture_fill = ElementTree.Element(qn("a:blipFill"))
        ElementTree.SubElement(picture_fill, qn("a:blip"), {qn("r:embed"): image_id})
        fills.insert(0, picture_fill)
        theme_part._blob = ElementTree.tostring(theme)
        presentation.save(path)

        result = self.check_quote(path, {"slide": 1, "shape": 1})
        self.assertEqual(result["limitations"], [
            "Slide 1: theme-referenced background images are unavailable."
        ])

    def test_slide_group_rejects_boolean_and_inherited_background_is_reported(self):
        path = self.root / "grouped.pptx"
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        group = slide.shapes.add_group_shape()
        group.shapes.add_textbox(0, 0, Inches(4), Inches(1)).text = "Grouped text"
        background = slide.slide_layout.slide_master.background.fill
        background.solid()
        fill = background._xPr.xpath("./a:solidFill")[0]
        fill.getparent().replace(fill, parse_xml(f'<a:blipFill {nsdecls("a")}><a:blip/></a:blipFill>'))
        presentation.save(path)

        result = extract_document(path)
        with self.assertRaisesRegex(ValueError, "locator"):
            verify_document(path, result["sha256"], {"slide": 1, "group": [True], "shape": 1},
                            "Grouped text")
        self.assertTrue(any("master" in message and "background" in message
                            for message in result["limitations"]))

    def test_word_heading_table_layout_and_policy_edits(self):
        def write_edition(name, emphasis=False, quote=POLICY):
            path = self.root / name
            document = Document()
            document.add_heading("Shipping policy", level=1)
            paragraph = document.add_paragraph()
            paragraph.add_run(quote[:12]).bold = emphasis
            final_run = paragraph.add_run(quote[12:])
            document.add_comment(final_run, text="Omitted reviewer note")
            document.add_table(rows=1, cols=1).cell(0, 0).text = "Standard shipping"
            document.save(path)
            return path

        heading = {"heading": "Shipping policy"}
        original = write_edition("original.docx")
        layout = write_edition("layout.docx", emphasis=True)
        revised = write_edition("revised.docx", quote=POLICY.replace("50,000", "30,000"))
        locator = {**heading, "paragraph": 2}
        before = self.check_quote(original, locator)
        after = self.check_quote(layout, locator)
        self.check_quote(original, {**heading, "table": 1, "row": 1, "column": 1}, "Standard shipping")
        self.assertNotEqual(before["sha256"], after["sha256"])
        self.assertEqual(before["passages"], after["passages"])
        self.assertTrue(any("comments" in message for message in before["limitations"]))
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            verify_document(layout, before["sha256"], locator, POLICY)
        with self.assertRaisesRegex(ValueError, "quote"):
            verify_document(revised, extract_document(revised)["sha256"], locator, POLICY)

    def test_meeting_note_and_unreadable_sources(self):
        note = self.root / "meeting.md"
        note.write_text("Decision:\n\nStandard shipping is free\nfor orders of KRW 50,000 or more.\n", encoding="utf-8")
        self.check_quote(note, {"start": 3, "end": 4})

        older = self.root / "policy.doc"
        older.write_bytes(b"old binary document")
        result = extract_document(older)
        self.assertEqual(result["passages"], [])
        self.assertTrue(any("Legacy" in message for message in result["limitations"]))

        broken = self.root / "broken.pptx"
        broken.write_bytes(b"not a presentation")
        result = extract_document(broken)
        self.assertEqual(result["passages"], [])
        self.assertTrue(result["limitations"])


if __name__ == "__main__":
    unittest.main()
