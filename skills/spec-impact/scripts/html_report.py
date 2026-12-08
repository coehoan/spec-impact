"""Render browser and history reports from the same checked analysis."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from evidence import UnverifiedEvidenceError, declared_path, lines, required_text, verify_manifest
from report_diagram import render_diagram


ASSETS = Path(__file__).resolve().parent.parent / "assets"
KINDS = ("change", "verify", "confirm")
DOCUMENT_EXTENSIONS = {
    ".md", ".markdown", ".txt", ".text", ".rst", ".adoc", ".pdf", ".doc", ".docx",
    ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".rtf",
}
DOCUMENT_LOCATION_FIELDS = ("sheet", "page", "slide", "group", "shape", "heading", "paragraph", "table", "row", "column")
LABELS = {
    "en": {
        "report": "Change impact report", "diagram": "Impact diagram", "legend": "Diagram legend",
        "diagram_core": "Core flow", "diagram_full": "Full flow", "diagram_node_count": "{count} components",
        "diagram_show_core": "Show core flow", "diagram_show_full": "Show full flow",
        "diagram_connection": "Connection details",
        "diagram_connection_hint": "Select an arrow or its label to see what flows between the components.",
        "findings": "Findings and evidence", "hint": "Expand a finding to see the evidence",
        "full_evidence": "View full evidence", "finding_evidence": "View finding evidence",
        "back_to_report": "Back to impact report",
        "filters": "Filter by assessment", "all": "All", "change": "Change required",
        "verify": "Verification only", "confirm": "Further confirmation required",
        "check": "What to verify", "scope": "Request and analysis scope", "request": "Original request",
        "baseline": "Baseline", "coverage": "Coverage", "limitations": "Limitations",
        "other": "Additional source evidence", "evidence": "Source evidence", "verified": "Excerpt verified",
        "unverified": "Excerpt unverified", "no_citations": "No source excerpt was available.",
        "recheck": "Reassessment required", "recheck_edit_location": "Edit location still unconfirmed",
        "show_code": "Show code", "hide_code": "Hide code",
        "edit_line": "Line to edit", "edit_lines": "Lines to edit",
        "location_sheet": "Sheet", "location_page": "Page", "location_slide": "Slide", "location_group": "Group",
        "location_shape": "Shape", "location_heading": "Heading", "location_paragraph": "Paragraph",
        "location_table": "Table", "location_row": "Row", "location_column": "Column",
        "no_findings": "No findings recorded.", "visible": "Visible findings",
    },
    "ko": {
        "report": "변경 영향 분석 보고서", "diagram": "영향 범위 다이어그램", "legend": "도형 범례",
        "diagram_core": "핵심 흐름", "diagram_full": "전체 흐름", "diagram_node_count": "{count}개 항목",
        "diagram_show_core": "핵심 흐름 보기", "diagram_show_full": "전체 흐름 보기",
        "diagram_connection": "연결 설명", "diagram_connection_hint": "화살표를 누르면 흐르는 데이터와 영향이 표시됩니다.",
        "findings": "판단과 근거", "hint": "항목을 펼쳐 근거 보기",
        "full_evidence": "전체 근거 보기", "finding_evidence": "항목 근거 보기",
        "back_to_report": "영향 보고서로 돌아가기",
        "filters": "판단별 필터", "all": "전체", "change": "수정 필요",
        "verify": "검증만 필요", "confirm": "추가 확인 필요",
        "check": "확인할 동작", "scope": "요청 원문과 분석 범위", "request": "요청 원문",
        "baseline": "분석 기준", "coverage": "분석 범위", "limitations": "확인하지 못한 범위",
        "other": "추가 참고 근거", "evidence": "출처 근거", "verified": "원문 일치", "unverified": "원문 미검증",
        "no_citations": "인용할 원문을 확보하지 못했습니다.",
        "recheck": "판단 재확인 필요", "recheck_edit_location": "수정 위치를 확인하지 못했습니다",
        "show_code": "코드 보기", "hide_code": "코드 접기",
        "edit_line": "수정할 줄", "edit_lines": "수정할 줄",
        "location_sheet": "시트", "location_page": "페이지", "location_slide": "슬라이드", "location_group": "그룹",
        "location_shape": "도형", "location_heading": "제목", "location_paragraph": "문단",
        "location_table": "표", "location_row": "행", "location_column": "열",
        "no_findings": "기록된 영향 항목이 없습니다.", "visible": "표시된 항목",
    },
}


def _list(value, field):
    if not isinstance(value, list):
        raise ValueError(f"{field} must be an array")
    return value


def _text_list(value, field):
    items = _list(value, field)
    if any(not isinstance(text, str) or not text.strip() for text in items):
        raise ValueError(f"{field} must contain non-empty strings")
    return items


def _labels(analysis):
    language = required_text(analysis, "language")
    if not re.fullmatch(r"[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8})*", language):
        raise ValueError("language must be a language tag such as en, ko or ko-KR")
    labels = LABELS.get(language.lower().split("-")[0], LABELS["en"]).copy()
    overrides = analysis.get("labels", {})
    if not isinstance(overrides, dict):
        raise ValueError("labels must be an object")
    for key in overrides:
        if key not in labels:
            raise ValueError(f"Unknown label: {key}")
        labels[key] = required_text(overrides, key)
    return language, labels


def _file_uri(path):
    uri = path.as_uri()
    return uri if not urlsplit(uri).netloc else None


def _source_link(location, uri):
    text = escape(location)
    if uri:
        return f'<a href="{escape(uri)}" target="_blank" rel="noopener noreferrer">{text} ↗</a>'
    return text


def _document_location(filename, locator, labels):
    if not isinstance(locator, dict):
        return filename
    parts = [filename]
    for key in DOCUMENT_LOCATION_FIELDS:
        value = locator.get(key)
        if key == "group" and isinstance(value, list) and all(type(number) is int for number in value):
            value = " › ".join(map(str, value))
        if type(value) in (str, int) and value:
            parts.append(f'{labels[f"location_{key}"]} {value}')
    cell_range = locator.get("range")
    if isinstance(cell_range, str) and cell_range:
        parts.append(cell_range)
    start, end = locator.get("start"), locator.get("end")
    if type(start) is int and type(end) is int and 1 <= start <= end:
        parts.append(f"L{start}" if start == end else f"L{start}–L{end}")
    return " · ".join(parts)


@dataclass(frozen=True)
class Citation:
    render_html: Callable[[tuple[int, ...]], str]
    markdown: str
    full_html: str
    verified: bool
    code_span: range | None
    edit_location: str | None


def _md_text(text):
    return re.sub(r"([\\`*_\[\]#!~|])", r"\\\1", escape(text, quote=False))


def _md_excerpt(text):
    longest = max((len(run) for run in re.findall(r"~+", text)), default=0)
    fence = "~" * max(3, longest + 1)
    newline = "" if text.endswith("\n") else "\n"
    return f"{fence}\n{text}{newline}{fence}"


def _code_disclosure(body, labels, *, status=""):
    return (
        '<details class="code-excerpt"><summary><span class="code-toggle">'
        f'<span class="show-code">{escape(labels["show_code"])}</span>'
        f'<span class="hide-code">{escape(labels["hide_code"])}</span>'
        f'</span>{status}</summary>{body}</details>'
    )


def _cite(entry, result, manifest, base, labels, original_request):
    verified = result["status"] == "verified"
    kind = entry["kind"]
    metadata = ""
    uri = None
    code_span = None
    edit_location = None
    caption_location = ""
    if kind == "code":
        root = entry.get("root", "?")
        relative = entry.get("path", "?")
        start, end = entry.get("start"), entry.get("end")
        source_file = f"{root}/{relative}"
        location = source_file
        if type(start) is int and type(end) is int:
            location += f" · L{start}" + (f"–L{end}" if end != start else "")
            if 1 <= start <= end:
                code_span = range(start, end + 1)
        if isinstance(relative, str) and Path(relative).suffix.lower() not in DOCUMENT_EXTENSIONS:
            edit_location = location
        if verified:
            root_path = declared_path(manifest, "roots", root, base)
            path = (root_path / relative).resolve()
            if path.is_relative_to(root_path):
                uri = _file_uri(path)
        code = [escape(line) for line in lines(entry["quote"])]
    else:
        source = entry.get("source", "?")
        declared = manifest.get("sources", {})
        filename = declared.get(source) if isinstance(declared, dict) and isinstance(source, str) else None
        location = f"{source} · {filename}" if isinstance(filename, str) else str(source)
        locator = entry.get("locator")
        locator_json = json.dumps(locator, ensure_ascii=False, separators=(", ", ": "))
        fingerprint = str(entry.get("sha256", "?"))
        metadata = f"{locator_json} · SHA-256 {fingerprint}"
        if verified:
            uri = _file_uri(declared_path(manifest, "sources", source, base))
        display_name = Path(filename).name if isinstance(filename, str) else ""
        caption_location = _source_link(_document_location(display_name or str(source), locator, labels), uri)
        excerpt = f'<blockquote>{escape(entry["quote"])}</blockquote>'
        repeats_request = " ".join(entry["quote"].split()) == original_request
    status = "verified" if verified else "unverified"
    caption = entry.get("title") or entry["id"]
    verdict = labels[status]
    if not verified:
        verdict += " · " + result["reason"]
    status_html = f'<span class="citation-status {status}">{escape(verdict)}</span>'
    opening = (
        f'<figure class="citation" data-evidence="{escape(entry["id"])}" data-status="{status}">'
        f'<figcaption><span>{escape(caption)}</span>{caption_location}</figcaption>'
    )
    if kind == "code":
        full_location = _source_link(location, uri)
        code_text = "\n".join(code)
        disclosure = _code_disclosure(f"<pre><code>{code_text}</code></pre>", labels)
        full_excerpt = f'<div class="code-location">{full_location}</div>{disclosure}'
    else:
        full_excerpt = excerpt
    full_html = opening + status_html + full_excerpt + "</figure>"

    def render_html(edit_lines):
        if kind == "code":
            if not verified or not edit_lines or edit_location is None:
                return ""
            title = escape(labels["edit_line"])
            numbered = "".join(
                f'<span class="line edit-line" title="{title}"><i aria-hidden="true">{number}</i>'
                f'<span>{code[number - start]}</span></span>'
                for number in edit_lines
            )
            snippet = f'<pre><code>{numbered}</code></pre>'
            numbers = ", ".join(f"L{number}" for number in edit_lines)
            source = _source_link(f"{source_file} · {numbers}", uri)
            body = _code_disclosure(f'<div class="code-location">{source}</div>{snippet}', labels, status=status_html)
        else:
            body = status_html if repeats_request else excerpt + status_html
        return opening + body + "</figure>"

    heading = f'{entry["id"]} · {caption}' if caption != entry["id"] else caption
    description = "\n\n".join(_md_text(part) for part in (location, metadata, verdict) if part)
    markdown = f"### {_md_text(heading)}\n\n{description}\n\n{_md_excerpt(entry['quote'])}"
    return Citation(render_html, markdown, full_html, verified, code_span, edit_location)


def _citations(manifest, base, labels, allowed_unverified, original_request):
    entries = _list(manifest.get("evidence"), "manifest.evidence")
    ids = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Evidence must be an object")
        key = required_text(entry, "id")
        if key in ids:
            raise ValueError(f"Duplicate evidence ID: {key}")
        ids.add(key)
        if required_text(entry, "kind") not in ("code", "document"):
            raise ValueError("Evidence kind must be code or document")
        required_text(entry, "quote")
        if "title" in entry:
            required_text(entry, "title")
    unknown = set(allowed_unverified) - ids
    if unknown:
        raise ValueError(f"Cannot allow unknown evidence IDs: {', '.join(sorted(unknown))}")
    if not entries:
        return {}
    results = verify_manifest(manifest, base)["results"]
    needs_recheck = [item for item in results if item["status"] != "verified"
                     and item["id"] not in allowed_unverified]
    if needs_recheck:
        raise UnverifiedEvidenceError(needs_recheck)
    return {e["id"]: _cite(e, r, manifest, base, labels, original_request)
            for e, r in zip(entries, results, strict=True)}


def _edit_lines(item, cited):
    edits = item.get("edit_lines", {})
    if not isinstance(edits, dict):
        raise ValueError("finding.edit_lines must map citation IDs to arrays of line numbers")
    if edits and item["kind"] != "change":
        raise ValueError(f"Edit lines require a change finding: {item['id']!r}")
    checked = {}
    for key, numbers in edits.items():
        if key not in item["evidence"]:
            raise ValueError(f"Edit line citation {key!r} is not evidence for finding {item['id']!r}")
        citation = cited[key]
        if citation.code_span is None:
            raise ValueError(f"Edit lines require a valid code range for evidence {key!r}")
        if not isinstance(numbers, list) or not numbers or any(
            type(number) is not int or number not in citation.code_span for number in numbers
        ):
            raise ValueError(f"Edit lines must be line numbers inside the cited range for evidence {key!r}")
        if citation.verified:
            checked[key] = tuple(sorted(set(numbers)))
    return checked


def _recheck_reason(item, cited, labels):
    if "recheck_reason" in item:
        return required_text(item, "recheck_reason")
    locations = [cited[key].edit_location for key in item.get("edit_lines", {})
                 if not cited[key].verified and cited[key].edit_location]
    return " · ".join([labels["recheck_edit_location"], *locations]) if locations else ""


def _finding(item, cited, labels, work_types, evidence_name):
    refs = item["evidence"]
    if len(refs) != len(set(refs)):
        raise ValueError(f"Finding {item['id']} repeats an evidence ID")
    unknown = set(refs).difference(cited)
    if unknown:
        raise ValueError(f"Finding {item['id']} refers to unknown evidence: {', '.join(sorted(unknown))}")
    edit_lines = _edit_lines(item, cited)
    evidence = "".join(cited[key].render_html(edit_lines[key]) for key in refs if key in edit_lines)
    evidence_link = ""
    if evidence_name and any(
        key not in edit_lines or cited[key].edit_location is None
        or len(edit_lines[key]) != len(cited[key].code_span) for key in refs
    ):
        href = escape(f'{evidence_name}#evidence-{item["id"]}')
        label = escape(labels["finding_evidence"])
        accessible_label = escape(f'{item["title"]} · {labels["finding_evidence"]}')
        evidence_link = (
            f'<a class="full-evidence-link finding-evidence-link" href="{href}" target="_blank" '
            f'rel="noopener" aria-label="{accessible_label}">{label} <span aria-hidden="true">↗</span></a>'
        )
    unresolved = sum(not cited[key].verified for key in refs)
    recheck = _recheck_reason(item, cited, labels)
    warning, recheck_detail = "", ""
    if recheck:
        warning = f'<small class="unverified"><strong>{escape(labels["recheck"])}</strong></small>'
        recheck_detail = f'<p class="unverified">{escape(recheck)}</p>'
    elif unresolved:
        warning = f'<small class="unverified">{escape(labels["unverified"])} · {unresolved}</small>'
    if not refs:
        evidence = f'<p class="unverified">{escape(labels["no_citations"])}</p>'
    kind = item["kind"]
    title = f'<strong>{escape(item["title"])}</strong>'
    if work_types:
        tags = "".join(f'<span class="work-type">{escape(work_type)}</span>' for work_type in work_types)
        title = f'<span class="finding-title">{title}{tags}</span>'
    return (
        f'<details class="finding" id="finding-{item["id"]}" data-kind="{kind}"><summary>'
        f'<span class="status {kind}">{escape(labels[kind])}</span><span class="location">'
        f'{title}<span>{escape(item["summary"])}</span>{warning}</span>'
        '<span class="expand" aria-hidden="true"></span></summary><div class="body">'
        f'{recheck_detail}<p>{escape(item["reason"])}</p>{evidence}'
        f'<p class="check"><strong>{escape(labels["check"])}</strong>'
        f'{escape(item["check"])}</p>{evidence_link}</div></details>',
        bool(evidence_link),
    )


def _findings(analysis, cited, limitations, labels, evidence_name):
    items = _list(analysis.get("findings"), "findings")
    finding_ids = set()
    used_evidence = set()
    rows = []
    has_evidence_links = False
    counts = Counter(all=len(items))
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Each finding must be an object")
        key = required_text(item, "id")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", key) or key in finding_ids:
            raise ValueError(f"Invalid or duplicate finding ID: {key}")
        finding_ids.add(key)
        kind = required_text(item, "kind")
        if kind not in KINDS:
            raise ValueError(f"Unknown finding kind: {kind}")
        for field in ("title", "summary", "reason", "check"):
            required_text(item, field)
        work_types = _text_list(item.get("work_types", []), "finding.work_types")
        if work_types and kind != "change":
            raise ValueError(f"Work types require a change finding: {key!r}")
        refs = _text_list(item.get("evidence"), "finding.evidence")
        if not refs and (kind != "confirm" or not limitations):
            raise ValueError("A finding needs citations or an explicit confirmation limitation")
        used_evidence.update(refs)
        counts[kind] += 1
        row, linked = _finding(item, cited, labels, work_types, evidence_name)
        rows.append(row)
        has_evidence_links |= linked
    if not rows:
        return f'<p class="empty">{escape(labels["no_findings"])}</p>', used_evidence, False
    buttons = []
    for kind in ("all", *KINDS):
        if not counts[kind]:
            continue
        pressed = "true" if kind == "all" else "false"
        buttons.append(
            f'<button type="button" data-filter="{kind}" aria-pressed="{pressed}">'
            f'{escape(labels[kind])}<b>{counts[kind]}</b></button>'
        )
    return (
        f'<nav class="filters" aria-label="{escape(labels["filters"])}">{"".join(buttons)}</nav>'
        f'<div class="list">{"".join(rows)}</div>', used_evidence, has_evidence_links
    )


def _markdown_report(analysis, cited, limitations, labels):
    blocks = [f"# {_md_text(analysis['title'])}", _md_text(analysis["summary"])]
    for key in ("request", "baseline", "coverage"):
        blocks.extend((f"## {_md_text(labels[key])}", _md_text(analysis[key])))
    if limitations:
        blocks.extend((f"## {_md_text(labels['limitations'])}",
                       "\n".join(f"- {_md_text(text)}" for text in limitations)))

    diagram = analysis["diagram"]
    if diagram["nodes"]:
        blocks.append(f"## {_md_text(diagram.get('title', labels['diagram']))}")
        lanes = {lane["id"]: lane["label"] for lane in diagram["lanes"]}
        nodes = {node["id"]: f'{lanes[node["lane"]]} / {node["label"]}' for node in diagram["nodes"]}
        blocks.append("\n".join(f"- {_md_text(name)}" for name in nodes.values()))
        edges = []
        for edge in diagram["edges"]:
            connection = f'{nodes[edge["from"]]} → {nodes[edge["to"]]}'
            if "label" in edge:
                connection += f' · {edge["label"]}'
            if "description" in edge and edge["description"] != edge.get("label"):
                connection += f' · {edge["description"]}'
            edges.append(f"- {_md_text(connection)}")
        if edges:
            blocks.append("\n".join(edges))

    blocks.append(f"## {_md_text(labels['findings'])}")
    if not analysis["findings"]:
        blocks.append(_md_text(labels["no_findings"]))
    for item in analysis["findings"]:
        heading = " · ".join([item["title"], labels[item["kind"]], *item.get("work_types", [])])
        blocks.append(f"### {_md_text(heading)}")
        recheck = _recheck_reason(item, cited, labels)
        if recheck:
            blocks.append(f"**{_md_text(labels['recheck'])}**\n\n{_md_text(recheck)}")
        blocks.extend((
            _md_text(item["summary"]),
            _md_text(item["reason"]),
            f"**{_md_text(labels['check'])}**\n\n{_md_text(item['check'])}",
        ))
        refs = ", ".join(item["evidence"]) or labels["no_citations"]
        blocks.append(f"**{_md_text(labels['evidence'])}**\n\n{_md_text(refs)}")
        edits = _edit_lines(item, cited)
        if edits:
            locations = [f'- {_md_text(key)} · {", ".join(f"L{number}" for number in numbers)}'
                         for key, numbers in edits.items()]
            blocks.append(f"**{_md_text(labels['edit_lines'])}**\n\n" + "\n".join(locations))
    if cited:
        blocks.append(f"## {_md_text(labels['evidence'])}")
        blocks.extend(item.markdown for item in cited.values())
    return "\n\n".join(blocks) + "\n"


def _evidence_report(analysis, cited, unused_evidence, labels, language, report_name, style):
    sections = []
    for item in analysis["findings"]:
        refs = item["evidence"]
        if not refs:
            continue
        excerpts = "".join(cited[key].full_html for key in refs)
        heading = escape(item["title"])
        assessment = escape(labels[item["kind"]])
        reason = escape(item["reason"])
        recheck = _recheck_reason(item, cited, labels)
        if recheck:
            warning = f'<p class="unverified"><strong>{escape(labels["recheck"])}</strong> · {escape(recheck)}</p>'
        else:
            warning = ""
        sections.append(f'<section class="evidence-section" id="evidence-{item["id"]}">'
                        f'<h2>{heading}</h2><p class="edition">{assessment}</p>{warning}<p>{reason}</p>'
                        f'{excerpts}</section>')
    if unused_evidence:
        excerpts = "".join(citation.full_html for citation in unused_evidence)
        sections.append(f'<section class="evidence-section"><h2>{escape(labels["other"])}</h2>{excerpts}</section>')
    title = escape(analysis["title"])
    heading = escape(labels["evidence"])
    back = f'<a class="full-evidence-link" href="{escape(report_name)}">{escape(labels["back_to_report"])}</a>'
    return f"""<!doctype html>
<html lang="{escape(language)}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · {heading} · spec-impact</title>
<style>{style}</style></head><body class="evidence-view">
<header class="head"><div class="top"><span class="brand">spec-impact</span>{back}</div></header>
<main><section class="overview"><h1>{heading}</h1><p>{title}</p></section>{"".join(sections)}</main>
</body></html>
"""


def render_reports(analysis: dict, manifest: dict, base: Path, *, allowed_unverified=(),
                   markdown_name: str | None = None, report_name: str | None = None,
                   evidence_name: str | None = None) -> tuple[str, str, str | None]:
    """Return the impact report, Markdown history and optional evidence view from one verification pass."""
    if not isinstance(analysis, dict) or not isinstance(manifest, dict):
        raise ValueError("Analysis and manifest must be JSON objects")
    for key in ("title", "summary", "request", "baseline", "coverage"):
        required_text(analysis, key)
    language, labels = _labels(analysis)
    limitations = _text_list(analysis.get("limitations", []), "limitations")
    original_request = " ".join(analysis["request"].split())
    cited = _citations(manifest, base, labels, allowed_unverified, original_request)
    if not cited and not limitations:
        raise ValueError("A report without evidence must explain its limitations")
    rows, used, has_evidence_links = _findings(analysis, cited, limitations, labels,
                                               evidence_name if report_name else None)
    if not analysis["findings"] and not limitations and not any(item.verified for item in cited.values()):
        raise ValueError("An assessment without findings or verified evidence must explain its limitations")
    diagram = analysis.get("diagram")
    if not isinstance(diagram, dict):
        raise ValueError("diagram must be an object")
    chart = render_diagram(diagram, analysis["findings"], labels)
    mapped = {node.get("finding") for node in diagram["nodes"]}
    for finding in analysis["findings"]:
        if finding["kind"] in ("change", "verify") and finding["id"] not in mapped:
            raise ValueError(f"Add a diagram node linked to finding {finding['id']!r}; an isolated node is valid")

    context = "".join(
        f'<div><dt>{escape(labels[key])}</dt><dd>{escape(analysis[key])}</dd></div>'
        for key in ("request", "baseline", "coverage")
    )
    if limitations:
        listing = "".join(f"<li>{escape(text)}</li>" for text in limitations)
        context += f'<div><dt>{escape(labels["limitations"])}</dt><dd><ul>{listing}</ul></dd></div>'
    unused_evidence = [item for key, item in cited.items() if key not in used]
    extra = "".join(item.render_html(()) for item in unused_evidence)
    if extra:
        extra = f'<h3>{escape(labels["other"])}</h3>' + extra
    if markdown_name:
        finding_action = (
            f'<a class="full-evidence-link" href="{escape(markdown_name)}" target="_blank" rel="noopener">'
            f'{escape(labels["full_evidence"])} <span aria-hidden="true">↗</span></a>'
        )
    else:
        finding_action = f'<span class="hint">{escape(labels["hint"])}</span>' if analysis["findings"] else ""
    open_scope = "" if analysis["findings"] else " open"
    report_style = (ASSETS / "report.css").read_text(encoding="utf-8")
    style = report_style + "\n" + (ASSETS / "diagram.css").read_text(encoding="utf-8")
    script = (ASSETS / "report.js").read_text(encoding="utf-8")
    title = escape(analysis["title"])
    html = f"""<!doctype html>
<html lang="{escape(language)}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · spec-impact</title>
<style>{style}</style></head><body>
<header class="head"><div class="top"><span class="brand">spec-impact</span><span class="edition">{escape(labels["report"])}</span></div></header>
<main><section class="overview"><h1>{title}</h1><p>{escape(analysis["summary"])}</p></section>
{chart}
<section class="impact"><div class="sectionhead"><h2>{escape(labels["findings"])}</h2>{finding_action}</div>
{rows}<div id="announce" class="sr" aria-live="polite" data-label="{escape(labels["visible"])}"></div></section>
<details class="scope"{open_scope}><summary>{escape(labels["scope"])}</summary><dl>{context}</dl>{extra}</details></main>
<script>{script}</script></body></html>
"""
    evidence_html = None
    if has_evidence_links:
        evidence_html = _evidence_report(analysis, cited, unused_evidence, labels, language, report_name, report_style)
    return html, _markdown_report(analysis, cited, limitations, labels), evidence_html
