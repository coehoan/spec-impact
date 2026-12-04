"""Extract and verify text evidence at document-specific locations."""

from hashlib import sha256 as _sha256
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree


def _add_passage(result, locator, text):
    normalized = " ".join(text.split())
    if normalized:
        result["passages"].append({"locator": locator, "text": normalized})


def _read_text(data, result):
    paragraph = []
    start = 0
    lines = data.decode("utf-8-sig").splitlines()
    for number, line in enumerate([*lines, ""], 1):
        if line.strip():
            if not paragraph:
                start = number
            paragraph.append(line)
        elif paragraph:
            _add_passage(result, {"start": start, "end": number - 1}, "\n".join(paragraph))
            paragraph.clear()


def _read_pdf(data, result):
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        result["limitations"].append("Encrypted PDF requires a decrypted copy.")
        return
    if reader.root_object.get("/AcroForm"):
        result["limitations"].append("PDF form field values are unavailable.")
    for number, page in enumerate(reader.pages, 1):
        if page.get("/Annots"):
            result["limitations"].append(f"Page {number}: annotations and form widgets are unavailable.")
        try:
            text = page.extract_text() or ""
        except Exception as error:
            result["limitations"].append(f"Page {number}: text extraction failed ({error}).")
        else:
            if not text.strip():
                result["limitations"].append(f"Page {number}: no extractable text.")
            _add_passage(result, {"page": number}, text)
        try:
            contains_images = bool(page.images)
        except Exception as error:
            result["limitations"].append(f"Page {number}: image inspection failed ({error}).")
        else:
            if contains_images:
                result["limitations"].append(f"Page {number}: image text requires OCR.")


def _add_sheet_run(result, sheet, run):
    first, last = run[0].coordinate, run[-1].coordinate
    cell_range = first if first == last else f"{first}:{last}"
    _add_passage(result, {"sheet": sheet.title, "range": cell_range},
                 "\t".join(str(cell.value) for cell in run))


def _read_excel(data, result):
    from openpyxl import load_workbook

    workbook = load_workbook(BytesIO(data), keep_links=False)
    try:
        for chart_sheet in workbook.chartsheets:
            result["limitations"].append(f"Chart sheet {chart_sheet.title}: chart content is unavailable.")
        for sheet in workbook.worksheets:
            # Normal worksheets store loaded cells sparsely. Rectangle-based iteration
            # would visit empty coordinates between distant occupied cells.
            cells = sorted(sheet._cells.values(), key=lambda cell: (cell.row, cell.column))
            if any(cell.comment is not None for cell in cells):
                result["limitations"].append(f"Worksheet {sheet.title}: cell comments are unavailable.")
            run = []
            has_formulas = False
            for cell in cells:
                if cell.value is None or not str(cell.value).strip():
                    continue
                if cell.data_type == "f":
                    has_formulas = True
                    if not isinstance(cell.value, str):
                        continue
                if run and (run[-1].row != cell.row or run[-1].column + 1 != cell.column):
                    _add_sheet_run(result, sheet, run)
                    run = []
                run.append(cell)
            if run:
                _add_sheet_run(result, sheet, run)
            if has_formulas:
                result["limitations"].append(
                    f"Worksheet {sheet.title}: formulas are not evaluated. "
                    "Only formulas stored as plain text are included."
                )
            if sheet._images or sheet._charts:
                result["limitations"].append(
                    f"Worksheet {sheet.title}: image and chart content is unavailable."
                )
    finally:
        workbook.close()


def _read_slide_shapes(shapes, slide_number, result, group_path=()):
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    for shape_number, shape in enumerate(shapes, 1):
        locator = {"slide": slide_number, "shape": shape_number}
        if group_path:
            locator["group"] = list(group_path)
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            _read_slide_shapes(shape.shapes, slide_number, result, (*group_path, shape_number))
            continue
        if shape._element.xpath(".//a:blipFill"):
            result["limitations"].append(
                f"Slide {slide_number}, shape {shape_number}: background picture text requires OCR."
            )
        if shape.has_table:
            for row_number, row in enumerate(shape.table.rows, 1):
                for column_number, cell in enumerate(row.cells, 1):
                    if not cell.is_spanned:
                        _add_passage(result, {**locator, "row": row_number, "column": column_number},
                                     cell.text)
        elif shape.has_text_frame:
            _add_passage(result, locator, shape.text_frame.text)
        else:
            result["limitations"].append(
                f"Slide {slide_number}, shape {shape_number}: image or unsupported object content "
                "is unavailable."
            )


def _theme_background_has_picture(master, index):
    from pptx.opc.constants import RELATIONSHIP_TYPE as RT
    from pptx.oxml.ns import qn

    try:
        theme = master.part.part_related_by(RT.THEME)
    except (KeyError, ValueError):
        return False

    try:
        position = int(index)
        if position in (0, 1000):
            return False
        # OOXML reserves 1001 and above for the separate background fill list.
        fill_list = "bgFillStyleLst" if position > 1000 else "fillStyleLst"
        offset = position - (1001 if position > 1000 else 1)
        if offset >= 0:
            root = ElementTree.fromstring(theme.blob)
            fills = root.find(f".//{qn('a:fmtScheme')}/{qn(f'a:{fill_list}')}")
            if fills is not None and offset < len(fills):
                return fills[offset].tag == qn("a:blipFill")
    except (TypeError, ValueError, ElementTree.ParseError):
        pass

    return any(relation.reltype == RT.IMAGE for relation in theme.rels.values())


def _report_slide_backgrounds(slide, slide_number, limitations):
    from pptx.oxml.ns import qn

    master = slide.slide_layout.slide_master
    background_found = False
    for placement, element in (
        ("slide", slide._element),
        ("layout", slide.slide_layout._element),
        ("master", master._element),
    ):
        if placement != "slide" and element.xpath("./p:cSld/p:spTree//a:blip"):
            limitations.append(f"Slide {slide_number}: inherited {placement} images require OCR.")

        backgrounds = element.xpath("./p:cSld/p:bg")
        if background_found or not backgrounds:
            continue
        background_found = True
        background = backgrounds[0]
        if background.find(f".//{qn('a:blipFill')}") is not None:
            limitations.append(f"Slide {slide_number}: {placement} background image requires OCR.")
        reference = background.find(qn("p:bgRef"))
        if reference is not None and _theme_background_has_picture(master, reference.get("idx")):
            limitations.append(f"Slide {slide_number}: theme-referenced background images are unavailable.")


def _read_powerpoint(data, result):
    from pptx import Presentation

    for slide_number, slide in enumerate(Presentation(BytesIO(data)).slides, 1):
        passage_count = len(result["passages"])
        _report_slide_backgrounds(slide, slide_number, result["limitations"])
        _read_slide_shapes(slide.shapes, slide_number, result)
        if passage_count == len(result["passages"]):
            result["limitations"].append(f"Slide {slide_number}: no extractable slide text.")
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            if slide.notes_slide.notes_text_frame.text.strip():
                result["limitations"].append(f"Slide {slide_number}: speaker notes are unavailable.")


def _read_word(data, result):
    from docx import Document
    from docx.text.paragraph import Paragraph

    document = Document(BytesIO(data))
    heading = ""
    paragraph_number = 0
    table_number = 0
    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            paragraph_number += 1
            if block.style and (block.style.style_id or "").startswith("Heading"):
                heading = " ".join(block.text.split())
            _add_passage(result, {"heading": heading, "paragraph": paragraph_number}, block.text)
            continue

        table_number += 1
        seen_cells = set()
        for row_number, row in enumerate(block.rows, 1):
            for column_number, cell in enumerate(row.cells, row.grid_cols_before + 1):
                if cell._tc in seen_cells:
                    continue
                seen_cells.add(cell._tc)
                locator = {"heading": heading, "table": table_number,
                           "row": row_number, "column": column_number}
                _add_passage(result, locator, cell.text)
                if cell.tables:
                    result["limitations"].append(f"Table {table_number}: nested tables are unavailable.")

    if document.element.xpath(".//w:drawing | .//w:pict | .//w:object"):
        result["limitations"].append("Embedded images, text boxes, and objects are unavailable.")
    if document.element.xpath(".//w:sdt | .//w:ins | .//w:del"):
        result["limitations"].append("Content controls and tracked changes may contain unreadable text.")
    related_parts = {relation.reltype.rsplit("/", 1)[-1] for relation in document.part.rels.values()}
    if "comments" in related_parts:
        result["limitations"].append("Word comments are unavailable.")
    if related_parts & {"header", "footer", "footnotes", "endnotes"}:
        result["limitations"].append("Headers, footers, footnotes, and endnotes are unavailable.")


_READERS = {
    ".pdf": ("pypdf", _read_pdf),
    ".xlsx": ("openpyxl", _read_excel),
    ".pptx": ("python-pptx", _read_powerpoint),
    ".docx": ("python-docx", _read_word),
    ".md": (None, _read_text),
    ".txt": (None, _read_text),
}


def _extract_bytes(data, extension, fingerprint):
    result = {"sha256": fingerprint, "passages": [], "limitations": []}
    if extension in {".doc", ".xls", ".ppt"}:
        result["limitations"].append(
            f"Legacy format {extension} is unavailable. Use a converted copy and cite that copy."
        )
        return result
    if extension not in _READERS:
        result["limitations"].append(f"Unsupported file extension: {extension or '(none)'}.")
        return result

    dependency, reader = _READERS[extension]
    try:
        reader(data, result)
    except ImportError as error:
        result["limitations"].append(f"{extension} requires {dependency} ({error}).")
    except Exception as error:
        result["limitations"].append(
            f"Could not fully read {extension} ({type(error).__name__}: {error}). "
            "Check whether the file is damaged or encrypted."
        )
    if not result["passages"]:
        result["limitations"].append("The document contains no extractable passages.")
    return result


def _same_locator(candidate, locator):
    if type(candidate) is not type(locator):
        return False
    if isinstance(candidate, dict):
        return candidate.keys() == locator.keys() and all(
            _same_locator(value, locator[key]) for key, value in candidate.items()
        )
    if isinstance(candidate, list):
        return len(candidate) == len(locator) and all(
            _same_locator(value, actual) for value, actual in zip(candidate, locator)
        )
    return candidate == locator


class DocumentSource:
    """A snapshot that checks identity before parsing and reuses extracted passages."""

    def __init__(self, path: Path):
        self._data = path.read_bytes()
        self._extension = path.suffix.lower()
        self._fingerprint = _sha256(self._data).hexdigest()
        self._extracted = None

    def extract(self) -> dict:
        if self._extracted is None:
            self._extracted = _extract_bytes(self._data, self._extension, self._fingerprint)
            self._data = b""
        return self._extracted

    def verify(self, sha256: str, locator: dict, quote: str) -> None:
        if not isinstance(locator, dict) or not locator:
            raise ValueError("Document locator must be a nonempty object.")
        if not isinstance(quote, str) or not quote.strip():
            raise ValueError("Document quote must be nonempty text.")
        if self._fingerprint != sha256:
            raise ValueError("Document fingerprint differs from the recorded source.")

        result = self.extract()
        for passage in result["passages"]:
            if _same_locator(passage["locator"], locator):
                if " ".join(quote.split()) in passage["text"]:
                    return
                raise ValueError("Document quote does not match the text at the recorded locator.")
        detail = " ".join(result["limitations"])
        raise ValueError(f"Document locator has no extractable passage. {detail}".rstrip())


def extract_document(path: Path) -> dict:
    """Return the fingerprint, ordered text passages, and extraction limitations."""
    return DocumentSource(path).extract()


def verify_document(path: Path, sha256: str, locator: dict, quote: str) -> None:
    """Raise ValueError if the excerpt cannot be verified at its recorded location."""
    try:
        source = DocumentSource(path)
    except OSError as error:
        raise ValueError(f"Could not read document: {error}") from error
    source.verify(sha256, locator, quote)
