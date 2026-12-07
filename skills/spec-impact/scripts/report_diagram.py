"""Lay out the report's service lanes as inline, linked SVG."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from html import escape
from math import ceil
from unicodedata import combining, east_asian_width

from evidence import required_text
from report_routes import route_edges, svg_path


_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
_KINDS = ("change", "verify", "confirm")


def _items(diagram, name):
    value = diagram.get(name)
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise ValueError(f"diagram.{name} must be a list of objects")
    return value


def _index(items, name):
    by_id = {}
    for item in items:
        identifier = required_text(item, "id")
        if not _ID.fullmatch(identifier) or identifier in by_id:
            raise ValueError(f"Invalid or duplicate {name} ID: {identifier!r}")
        by_id[identifier] = item
    return by_id


def _text_width(text, *, caption=False):
    # Approximate 12.2 px node text and 10.4 px edge text independently.
    width = 0
    for char in text:
        if combining(char):
            continue
        if east_asian_width(char) in ("W", "F"):
            width += 12.8
        elif char in "MW@%&mw":
            width += 11.5
        elif char in " .,il!':|ftj":
            width += 4
        elif char.isascii() and (char.islower() or char.isdigit()):
            width += 7.5
        else:
            width += 9.5
    return ceil(width * (0.85 if caption else 1))


def _wrap_label(text, limit=142):
    current = ""
    lines = []
    for char in " ".join(text.split()):
        if _text_width(current) + _text_width(char) > limit:
            boundary = current.rfind(" ")
            if boundary > 0 and char != " ":
                lines.append(current[:boundary])
                current = current[boundary + 1:]
            else:
                lines.append(current)
                current = ""
        if current or char != " ":
            current += char
    return [*lines, current]


@dataclass
class Node:
    id: str
    lane: str
    column: int
    label: str
    finding: str | None
    kind: str
    lines: list[str]
    width: int
    height: int
    x: int = 0
    y: int = 0

    @property
    def center_y(self):
        return self.y + self.height // 2


def _nodes(items, lanes, findings):
    nodes = {}
    for key, item in _index(items, "node").items():
        label = required_text(item, "label")
        lane = required_text(item, "lane")
        if lane not in lanes:
            raise ValueError(f"Node {key!r} references unknown lane {lane!r}")
        column = item.get("column")
        if type(column) is not int or column < 0:
            raise ValueError(f"Node {key!r} needs a nonnegative integer column")
        finding = item.get("finding")
        kind = "context"
        if finding is not None:
            if not isinstance(finding, str) or finding not in findings:
                raise ValueError(f"Node {key!r} references unknown finding {finding!r}")
            kind = findings[finding].get("kind")
            if kind not in _KINDS:
                raise ValueError(f"Unknown finding category for node {key!r}")
        lines = _wrap_label(label)
        width = max(66, 32 + max(map(_text_width, lines)))
        nodes[key] = Node(key, lane, column, label, finding, kind, lines, width,
                          32 + (len(lines) - 1) * 16)
    return nodes


def _edges(items, nodes):
    edges = []
    for item in items:
        start, end = required_text(item, "from"), required_text(item, "to")
        if start not in nodes or end not in nodes:
            raise ValueError(f"Diagram edge references unknown endpoint: {start!r} -> {end!r}")
        label = required_text(item, "label") if "label" in item else ""
        description = required_text(item, "description") if "description" in item else label
        edges.append((nodes[start], nodes[end], label, description))
    return edges


def _core_nodes(diagram, nodes, edges):
    main = {node.id for node in nodes.values() if node.kind in ("change", "verify")}
    if "core_nodes" in diagram:
        requested = diagram["core_nodes"]
        if not isinstance(requested, list) or not requested or any(
            not isinstance(key, str) or key not in nodes for key in requested
        ) or len(set(requested)) != len(requested) or not main.issubset(requested):
            raise ValueError("diagram.core_nodes must list unique node IDs and include every change and verification node")
        return set(requested)
    if not main:
        return set(nodes)
    upstream = defaultdict(list)
    for source, target, _, _ in edges:
        if source.kind == "context":
            upstream[target.id].append(source.id)
    pending = list(main)
    while pending:
        for predecessor in upstream[pending.pop()]:
            if predecessor not in main:
                main.add(predecessor)
                pending.append(predecessor)
    return main


def _layout(lanes, nodes, edges):
    # Sparse column numbers express ordering, not empty space.
    columns = sorted({node.column for node in nodes.values()})
    column_index = {column: index for index, column in enumerate(columns)}
    widths = defaultdict(int)
    gaps = defaultdict(lambda: 40)
    cells = defaultdict(lambda: defaultdict(list))
    for node in nodes.values():
        widths[node.column] = max(widths[node.column], node.width)
        cells[node.lane][node.column].append(node)
    for start, end, label, _ in edges:
        if column_index[end.column] == column_index[start.column] + 1:
            gaps[start.column] = max(gaps[start.column], 16 + _text_width(_wrap_label(label)[0], caption=True))

    x = 26
    bounds = {}
    for column in columns:
        bounds[column] = x, x + widths[column]
        for lane_cells in cells.values():
            for node in lane_cells.get(column, []):
                node.x = x + (widths[column] - node.width) // 2
        x += widths[column] + (gaps[column] if column != columns[-1] else 26)

    width = max(x, max(_text_width(label) + 44 for label in lanes.values()),
                max((_text_width(_wrap_label(label)[0], caption=True) + 32 for _, _, label, _ in edges), default=0))
    bands = []
    top = 8
    for lane, title in lanes.items():
        rows = cells[lane].values()
        y = top + 25
        for i in range(max(map(len, rows), default=0)):
            row = [column[i] for column in rows if i < len(column)]
            height = max(node.height for node in row)
            for node in row:
                node.y = y + (height - node.height) // 2
            y += height + 10
        height = max(36, y - top)
        bands.append(
            f'<g class="workflow-band" data-lane="{lane}">'
            f'<rect x="8" y="{top}" width="{width - 16}" height="{height}" rx="12"/>'
            f'<text x="24" y="{top + 17}">{escape(title)}</text></g>'
        )
        top += height + 4
    return width, top + 4, bands, column_index, bounds


def _overlaps(box, occupied):
    return any(a < box[2] and c > box[0] and b < box[3] and d > box[1] for a, b, c, d in occupied)


def _route_caption(points, half_width, occupied, width):
    segments = list(zip(points, points[1:]))
    horizontal = sorted(
        ((abs(a[0] - b[0]), (a[0] + b[0]) // 2, a[1] - 6) for a, b in segments if a[1] == b[1]),
        reverse=True,
    )
    candidates = [(x, y) for length, x, y in horizontal if length >= 2 * half_width]
    vertical = sorted(
        ((abs(a[1] - b[1]), a[0], (a[1] + b[1]) // 2 + 4) for a, b in segments if a[0] == b[0]),
        reverse=True,
    )
    for length, x, y in vertical:
        if length >= 24:
            candidates.extend(((x + half_width + 4, y), (x - half_width - 4, y)))
    for x, y in candidates:
        box = (x - half_width, y - 11, x + half_width, y + 2)
        if box[0] >= 0 and box[1] >= 0 and box[2] <= width and not _overlaps(box, occupied):
            return x, y, box
    return None


def _draw_edges(edges, nodes, columns, bounds, width, height, prefix, boxed):
    paths, captions = [], []
    occupied_labels = []
    outgoing = Counter(start.id for start, _, _, _ in edges)
    incoming = Counter(end.id for _, end, _, _ in edges)
    complex_graph = (
        max(outgoing.values(), default=0) > 3
        or max(incoming.values(), default=0) > 1
        or any(columns[end.column] != columns[start.column] + 1 for start, end, _, _ in edges)
    )
    routes = route_edges(nodes.values(), [edge[:3] for edge in edges], width, height) if complex_graph else [[] for _ in edges]
    node_boxes = [(n.x, n.y, n.x + n.width, n.y + n.height) for n in nodes.values()] if complex_graph else []
    track = height + 10
    for index, ((start, end, label, description), points) in enumerate(zip(edges, routes, strict=True)):
        x1, y1 = start.x + start.width, start.center_y
        x2, y2 = end.x - 5, end.center_y
        # Let the curve level off before the arrowhead, even at the column's leftmost node.
        approach_x = bounds[end.column][0] - 18
        mid = (bounds[start.column][1] + bounds[end.column][0]) // 2
        # Short labels sit in the column gap. A title retains the full contract.
        lines = _wrap_label(label)
        caption = lines[0] + ("…" if len(lines) > 1 else "")
        label_y = (y1 + y2) // 2 - 6
        half = _text_width(caption, caption=True) // 2 + 4
        label_x = max(half, min(width - half, mid))
        label_box = (label_x - half, label_y - 11, label_x + half, label_y + 2)
        visible_caption = caption
        straight_y = None
        if points:
            path = svg_path(points)
            if all(y == points[0][1] for _, y in points):
                straight_y = points[0][1]
            label_position = _route_caption(points, half, [*node_boxes, *occupied_labels], width) if caption else None
            if label_position:
                label_x, label_y, label_box = label_position
                occupied_labels.append(label_box)
            else:
                visible_caption = ""
        elif columns[end.column] == columns[start.column] + 1 and (not caption or not _overlaps(label_box, occupied_labels)):
            exit_x = bounds[start.column][1]
            curve_mid = (exit_x + approach_x) // 2
            path = (f"M{x1} {y1} H{exit_x} "
                    f"C{curve_mid} {y1} {curve_mid} {y2} {approach_x} {y2} H{x2}")
            if y1 == y2:
                straight_y = y1
            if caption:
                occupied_labels.append(label_box)
        else:
            # Keep a connection visible when a tightly packed port cannot reach the grid.
            right, left = bounds[start.column][1] + 12, approach_x - 4
            bend = 4 if left > right else -4
            path = (f"M{x1} {y1} H{right - 4} q4 0 4 4 V{track - 4} q0 4 {bend} 4 "
                    f"H{left - bend} Q{left} {track} {left} {track - 4} "
                    f"V{y2 + 4} q0 -4 4 -4 H{x2}")
            label_y = track - 4
            track += 18 if caption else 10
        color = "blue" if end.kind == "change" else "gray"
        connection = f"{start.label} → {end.label}"
        title = f"{connection} · {label}" if label else connection
        paths.append(
            f'<path data-edge="{index}" data-from="{start.id}" data-to="{end.id}" class="edge-{color}" '
            f'data-connection="{escape(connection)}" data-description="{escape(description)}" '
            f'd="{path}" marker-end="url(#{prefix}-arrow-{color})">'
            f'<title>{escape(title)}</title></path>'
        )
        if visible_caption:
            if boxed:
                if straight_y is not None and label_y + 5 >= straight_y - 4:
                    label_y -= 6
                captions.append(
                    f'<g class="edge-caption" data-edge="{index}"><title>{escape(label)}</title>'
                    f'<rect x="{label_x - half}" y="{label_y - 11}" width="{half * 2}" height="16" rx="4"/>'
                    f'<text x="{label_x}" y="{label_y}">{escape(caption)}</text></g>'
                )
            else:
                captions.append(f'<text data-edge="{index}" x="{label_x}" y="{label_y}"><title>{escape(label)}</title>'
                                f'{escape(caption)}</text>')
    return paths, captions, track if track > height + 10 else height


_ICONS = {
    "context": '<rect x="1.5" y="2" width="11" height="9.5" rx="2"/><path d="M2 5h10"/>',
    "change": '<path d="m2 9-.6 3 3-.6 7.5-7.6-2.4-2.4zM8 3l2.5 2.5"/>',
    "verify": '<path d="m2 7 3 3 7-7"/>',
    "confirm": '<path d="M4 4a3 3 0 0 1 6 0c0 2-3 2.5-3 4.5M7 11.5v.4"/>',
}


def _draw_node(node, labels):
    accessible = node.label
    attributes = f'data-node="{node.id}" data-lane="{node.lane}" class="part n-{node.kind}"'
    tag = "g"
    if node.finding:
        tag = "a"
        accessible += f" · {labels[node.kind]}"
        attributes += f' data-finding="{node.finding}" href="#finding-{node.finding}"'
    icon = _ICONS[node.kind]
    x, y = node.x, node.y
    text = "".join(f'<tspan x="{x + 24}" y="{y + 20 + 16 * i}">{escape(line)}</tspan>'
                   for i, line in enumerate(node.lines))
    return (
        f'<{tag} {attributes} aria-label="{escape(accessible)}"><title>{escape(accessible)}</title>'
        f'<rect class="shell" x="{x}" y="{y}" width="{node.width}" height="{node.height}" rx="9"/>'
        f'<g class="node-icon" transform="translate({x + 7} {node.center_y - 7})">{icon}</g>'
        f'<text class="node-name">{text}</text></{tag}>'
    )


def _view(nodes, lanes, edges, title, labels, mode, hidden=False):
    prefix = f"impact-{mode}"
    width, height, bands, columns, bounds = _layout(lanes, nodes, edges)
    paths, captions, height = _draw_edges(edges, nodes, columns, bounds, width, height, prefix, mode == "core")
    markers = "".join(
        f'<marker id="{prefix}-arrow-{name}" viewBox="0 0 9 8" refX="5.5" refY="4" '
        f'markerUnits="userSpaceOnUse" markerWidth="9" markerHeight="8" orient="auto">'
        f'<path d="M0 0.5L9 4L0 7.5Z" fill="{color}"/></marker>'
        for name, color in (("blue", "#285ae4"), ("gray", "#8092af"))
    )
    hidden_attr = ' hidden="hidden"' if hidden else ""
    count = labels["diagram_node_count"].replace("{count}", str(len(nodes)))
    summary = f'{labels[f"diagram_{mode}"]} · {count}'
    present = {node.kind for node in nodes.values()}
    legend = "".join(f'<span><i class="key-{kind}" aria-hidden="true"></i>'
                     f'{escape(labels[kind])}</span>' for kind in _KINDS if kind in present)
    key = f'<div class="diagram-key" data-diagram-key="{mode}"{hidden_attr}>{legend}</div>' if legend else ""
    return (
        f'<figure class="flow-view" id="diagram-{mode}" data-diagram-view="{mode}" '
        f'data-summary="{escape(summary)}"{hidden_attr}>'
        f'<div class="diagram-scroll" role="region" aria-label="{escape(title)}" tabindex="0">'
        f'<svg class="impact-diagram" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'data-selected-marker="url(#{prefix}-arrow-blue)" role="group" aria-labelledby="{prefix}-title" '
        f'xmlns="http://www.w3.org/2000/svg">'
        f'<title id="{prefix}-title">{escape(title)}</title><defs>{markers}</defs>'
        f'<g class="workflow-bands">{"".join(bands)}</g><g class="edges">{"".join(paths)}</g>'
        f'<g class="edge-name" text-anchor="middle">{"".join(captions)}</g>'
        f'{"".join(_draw_node(node, labels) for node in nodes.values())}</svg></div></figure>', key, summary,
    )


def render_diagram(diagram, findings, labels):
    """Render a validated graph and a focused view when it can omit secondary branches."""
    if not isinstance(diagram, dict):
        raise ValueError("diagram must be an object")
    lanes = {key: required_text(item, "label")
             for key, item in _index(_items(diagram, "lanes"), "lane").items()}
    nodes = _nodes(_items(diagram, "nodes"), lanes, _index(findings, "finding"))
    edges = _edges(_items(diagram, "edges"), nodes)
    title = required_text(diagram, "title") if "title" in diagram else labels["diagram"]
    focused = _core_nodes(diagram, nodes, edges)
    if not nodes:
        return ""

    has_core = len(focused) < len(nodes)
    full, full_key, _ = _view(nodes, lanes, edges, title, labels, "full", hidden=has_core)
    core, core_key, controls = "", "", ""
    if has_core:
        core_nodes = {key: node for key, node in nodes.items() if key in focused}
        active_lanes = {node.lane for node in core_nodes.values()}
        core_lanes = {key: label for key, label in lanes.items() if key in active_lanes}
        core_edges = [edge for edge in edges if edge[0].id in focused and edge[1].id in focused]
        core, core_key, summary = _view(core_nodes, core_lanes, core_edges, title, labels, "core")
        show_full = escape(f'{labels["diagram_show_full"]} ({len(nodes)})')
        show_core = escape(labels["diagram_show_core"])
        controls = (f'<p class="diagram-mode" data-diagram-mode="mode">{escape(summary)}</p>'
                    f'<button class="diagram-toggle" type="button" data-show-full="{show_full}" '
                    f'data-show-core="{show_core}" aria-controls="diagram-full" aria-expanded="false">{show_full}</button>')
    detail = ""
    if edges:
        detail = ('<div class="diagram-detail" aria-live="polite" aria-atomic="true">'
                  f'<strong data-edge-heading="heading">{escape(labels["diagram_connection"])}</strong>'
                  f'<p data-edge-detail="detail">{escape(labels["diagram_connection_hint"])}</p></div>')
    return (
        f'<section class="diagram-section" aria-labelledby="diagram-heading"><header class="diagram-head">'
        f'<h2 id="diagram-heading">{escape(title)}</h2>{controls}</header>'
        f'{full}{core}{detail}{full_key}{core_key}</section>'
    )
