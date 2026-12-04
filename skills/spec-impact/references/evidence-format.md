# Evidence manifest

Use one JSON object with a nonempty `evidence` array. Each citation needs a unique string `id`, a `kind`, and a nonempty `quote`. The optional `roots` and `sources` objects declare paths used by the corresponding citations. Absolute declaration paths are allowed. Relative declaration paths resolve against the manifest's directory.

Use `document` for written requirements and supporting documents, including Markdown and plain text stored in a repository. Use `code` for implementation files, migrations, and configuration that drives application behavior.

When preparing a report, add a `title` in the user's language that explains what each excerpt establishes, such as “Where checkout writes the fee”. The field is optional for older manifests. A finding references the citation by `id`. Keep the excerpt verbatim even when adding a descriptive title.

- For `code`, give the `root` alias, the repository-relative file `path`, and the inclusive, one-based `start` and `end` line numbers. Copy the complete lines verbatim. The checker normalizes line endings and disregards a final line terminator.
- For `document`, give the `source` alias, the lowercase hex `sha256` emitted by extraction, and a complete `locator` returned with the passage. The checker requires the same file bytes and looks for the quote as a case-sensitive substring of the passage. Runs of whitespace in both strings are treated as a single space. Give each original, revision, or converted copy its own source alias and fingerprint. Each verification run reads a document path once and checks every citation against that snapshot.

For the example below, put a UTF-8 `meeting.md` beside the manifest containing the document quote followed by one LF. Put `src/shipping.py` under the declared `shop` directory with the two illustrated lines, or replace the paths and quotes with evidence extracted from your own files.

```json
{
  "roots": {
    "api": "./shop"
  },
  "sources": {
    "policy": "./meeting.md"
  },
  "evidence": [
    {
      "id": "e1",
      "kind": "code",
      "root": "api",
      "path": "src/shipping.py",
      "start": 1,
      "end": 2,
      "quote": "def standard_shipping_fee(subtotal):\n    return 0 if subtotal >= 50_000 else 3_000"
    },
    {
      "id": "d1",
      "kind": "document",
      "source": "policy",
      "sha256": "5f49eb4df48ebed8ad2fb74722584b8ffa065629d57885a73b6e313379332cc2",
      "locator": {"start": 1, "end": 1},
      "quote": "Standard shipping is free for orders of KRW 30,000 or more."
    }
  ]
}
```

## Extracted document evidence

Extraction returns `sha256`, an ordered `passages` array of `locator` and `text` pairs, and a `limitations` array. Use the returned locator unchanged. Numeric positions are one-based.

| Source | Locator example | Passage |
|---|---|---|
| PDF | `{"page": 4}` | Text extracted from the fourth page. |
| Excel | `{"sheet": "Shipping policy", "range": "C12:D12"}` | Values from a contiguous run of populated cells in one worksheet row. An isolated cell has a range such as `"D12"`. |
| PowerPoint text | `{"slide": 2, "shape": 3}` | Text from the third shape of the second slide. A nested shape also has a `group` array with its enclosing shape positions, from outermost to innermost. |
| PowerPoint table | `{"slide": 2, "shape": 4, "row": 2, "column": 1}` | An individual cell in the shape's table. |
| Word paragraph | `{"heading": "Shipping policy", "paragraph": 5}` | The fifth top-level body paragraph. Heading paragraphs count toward the index. The nearest preceding or current heading supplies `heading`, which is empty before the first heading. |
| Word table | `{"heading": "Shipping policy", "table": 2, "row": 1, "column": 2}` | An individual cell in the second top-level body table, with the heading at the table's position in the document. |
| UTF-8 text or Markdown | `{"start": 3, "end": 4}` | One block of consecutive nonblank lines at the given inclusive line range. Markdown syntax stays in the extracted text. |

Capture the relevant original chat or meeting-note wording in a UTF-8 text or Markdown file before citing it. Preserve that captured version with the evidence. If two editions differ in layout, compare the passage text and nearby context to match corresponding statements across rows, slides, or paragraphs. Use the locator and fingerprint from each edition when citing it.

Review the extraction limitations before drawing conclusions from missing text. Scanned pages and embedded images require a separate readable source or OCR. PDF text order depends on the file. PDF annotations and interactive form values are outside page text extraction. Excel extraction uses stored cell values and formula text without reproducing display formatting or calculating formulas. Excel cell comments and chart sheets require separate review. PowerPoint extraction reads slide text and tables. Image-based slide, shape, layout, and master backgrounds require separate review. Word extraction reads top-level body paragraphs and table cells. Reviewer comments require separate review. Legacy binaries and encrypted Office files require a readable copy. Carry unresolved limitations into the report.
