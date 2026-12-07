import re
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/spec-impact/scripts"))
from html_report import LABELS
from report_diagram import Node, render_diagram
from report_routes import route_edges


class DiagramTests(unittest.TestCase):
    labels = {**LABELS["en"], "diagram": "Rule changes", "change": "Change", "verify": "Verify", "confirm": "Confirm"}
    findings = [{"id": "edit-rule", "kind": "change", "title": "Apply new rule"}]

    def setUp(self):
        self.graph = {
            "lanes": [{"id": "api", "label": "API"}, {"id": "job", "label": "Async jobs"}],
            "nodes": [
                {"id": "route", "label": 'Route <owner & "type">', "lane": "api", "column": 0},
                {"id": "other", "label": "다른 경로", "lane": "api", "column": 0},
                {"id": "write", "label": "Write", "lane": "api", "column": 1, "finding": "edit-rule"},
                {"id": "retry", "label": "Retry", "lane": "job", "column": 20},
            ],
            "edges": [
                {"from": "route", "to": "write"},
                {"from": "retry", "to": "route", "label": "retry"},
                {"from": "write", "to": "write", "label": "local loop"},
            ],
        }

    def test_edges_jumps_and_layout_are_derived_from_graph(self):
        svg = ET.fromstring(render_diagram(self.graph, self.findings, self.labels)).find(".//{*}svg")
        self.assertEqual({(p.get("data-from"), p.get("data-to")) for p in svg.findall(".//{*}path[@data-to]")},
                         {("route", "write"), ("retry", "route"), ("write", "write")})
        link = svg.find(".//{*}a")
        self.assertEqual((link.get("href"), link.get("data-finding")), ("#finding-edit-rule", "edit-rule"))
        bands = svg.findall(".//{*}g[@class='workflow-band']/{*}rect")
        self.assertEqual(int(bands[1].get("y")) - int(bands[0].get("y")) - int(bands[0].get("height")), 4)
        self.assertLess(int(svg.get("width")), 900)
        boxes = [svg.find(f".//*[@data-node='{key}']/{{*}}rect") for key in ("route", "other")]
        self.assertLess(int(boxes[0].get("y")) + int(boxes[0].get("height")), int(boxes[1].get("y")))
        self.assertEqual(svg.find(".//*[@data-node='route']/{*}title").text, 'Route <owner & "type">')

    def test_shared_caption_text_is_linked_to_distinct_arrows(self):
        edges = [
            {"from": "route", "to": "write", "label": "Write"},
            {"from": "other", "to": "retry", "label": "Write"},
        ]
        svg = ET.fromstring(render_diagram({**self.graph, "edges": edges}, self.findings, self.labels)).find(".//{*}svg")
        arrows = {path.get("data-edge"): path.find("{*}title").text
                  for path in svg.findall(".//{*}path[@data-to]")}
        self.assertEqual(len(arrows), 2)
        captions = svg.findall(".//{*}g[@class='edge-name']/{*}text")
        self.assertEqual(len(captions), 2)
        self.assertEqual({caption.get("data-edge") for caption in captions}, set(arrows))
        for caption in captions:
            self.assertTrue(arrows[caption.get("data-edge")].endswith(caption.find("{*}title").text))

    def test_empty_graph_and_invalid_references(self):
        self.assertEqual(render_diagram(dict(lanes=[], nodes=[], edges=[]), [], self.labels), "")
        for group, key, value in (("nodes", "column", True), ("nodes", "lane", "missing"),
                                  ("nodes", "id", 'x" &'), ("nodes", "finding", "absent"),
                                  ("edges", "to", "absent")):
            original = self.graph[group][0]
            with self.subTest(key=key), self.assertRaises(ValueError):
                render_diagram({**self.graph, group: [{**original, key: value}, *self.graph[group][1:]]},
                               self.findings, self.labels)

    def test_cross_lane_arrow_has_a_straight_approach_longer_than_its_head(self):
        self.graph["nodes"][2]["lane"] = "job"
        self.graph["edges"] = self.graph["edges"][:1]
        svg = ET.fromstring(render_diagram(self.graph, self.findings, self.labels)).find(".//{*}svg")
        edge = svg.find(".//*[@data-from='route'][@data-to='write']")
        marker = svg.find(f".//*[@id='{edge.get('marker-end')[5:-1]}']")
        target = svg.find(".//*[@data-node='write']/{*}rect")
        arrival = re.search(r"(-?\d+) (-?\d+) H(-?\d+)$", edge.get("d"))
        self.assertIsNotNone(arrival)
        curve_x, y, shaft_end = map(int, arrival.groups())
        self.assertGreater(shaft_end - curve_x, float(marker.get("markerWidth")))
        self.assertEqual(y, int(target.get("y")) + int(target.get("height")) // 2)
        tip_x = shaft_end + float(marker.get("markerWidth")) - float(marker.get("refX"))
        clearance = int(target.get("x")) - tip_x
        self.assertGreater(clearance, 0)
        self.assertLessEqual(clearance, 2)

    def test_skipped_column_routes_around_a_node_and_fanout_uses_separate_ports(self):
        source = Node("source", "order", 0, "Source", None, "context", [], 80, 40, x=26, y=70)
        blocker = Node("middle", "order", 1, "Middle", None, "context", [], 80, 40, x=150, y=70)
        receipt = Node("receipt", "order", 2, "Receipt", None, "context", [], 80, 40, x=310, y=70)
        export = Node("export", "jobs", 2, "Export", None, "context", [], 80, 40, x=310, y=160)
        routes = route_edges([source, blocker, receipt, export],
                             [(source, receipt, ""), (source, export, "")], 420, 220)
        self.assertTrue(all(routes))
        self.assertNotEqual(routes[0][0], routes[1][0])
        for route, target in zip(routes, (receipt, export), strict=True):
            self.assertEqual(route[0][0], source.x + source.width)
            self.assertEqual(route[-1][0], target.x - 5)
            self.assertLess(max(y for _, y in route), 200)
            for (x1, y1), (x2, y2) in zip(route, route[1:]):
                if y1 == y2:
                    crosses = (blocker.y < y1 < blocker.y + blocker.height
                               and min(x1, x2) < blocker.x + blocker.width and max(x1, x2) > blocker.x)
                else:
                    self.assertEqual(x1, x2)
                    crosses = (blocker.x < x1 < blocker.x + blocker.width
                               and min(y1, y2) < blocker.y + blocker.height and max(y1, y2) > blocker.y)
                self.assertFalse(crosses)

    def test_four_column_korean_policy_fits_compact_desktop(self):
        graph = {
            "lanes": [{"id": key, "label": label} for key, label in
                      (("cart", "장바구니"), ("order", "주문"), ("external", "외부 연동"))],
            "nodes": [
                {"id": key, "label": label, "column": column, "lane": lane}
                for key, label, column, lane in (
                    ("total", "상품 합계", 0, "order"), ("cartNote", "장바구니 안내", 1, "cart"),
                    ("checkout", "결제창", 1, "order"), ("database", "주문 DB", 2, "order"),
                    ("receipt", "주문 영수증", 3, "order"), ("publish", "합계 전송", 1, "external"),
                    ("market", "외부 쇼핑몰", 2, "external"),
                )
            ],
            "edges": [
                {"from": "total", "to": "cartNote"}, {"from": "total", "to": "checkout"},
                {"from": "total", "to": "publish"},
                {"from": "checkout", "to": "database", "label": "배송비 저장"},
                {"from": "database", "to": "receipt", "label": "저장값 조회"},
                {"from": "publish", "to": "market", "label": "cart.preview"},
            ],
        }
        svg = ET.fromstring(render_diagram(graph, [], self.labels)).find(".//{*}svg")
        self.assertLessEqual(int(svg.get("width")), 660)
        self.assertEqual(len(svg.findall(".//*[@data-node]")), 7)

    def test_core_view_keeps_upstream_context_and_full_view_retains_external_flow(self):
        graph = {
            "lanes": [{"id": "store", "label": "Store"}, {"id": "partner", "label": "Partner"}],
            "nodes": [
                {"id": "cart", "label": "Cart", "lane": "store", "column": 0},
                {"id": "checkout", "label": "Checkout", "lane": "store", "column": 1, "finding": "edit-rule"},
                {"id": "order", "label": "Order DB", "lane": "store", "column": 2},
                {"id": "receipt", "label": "Receipt", "lane": "store", "column": 3, "finding": "receipt"},
                {"id": "export", "label": "Publisher", "lane": "partner", "column": 1},
                {"id": "external", "label": "Widget", "lane": "partner", "column": 2, "finding": "external"},
            ],
            "edges": [
                {"from": "cart", "to": "checkout", "label": "Subtotal"},
                {"from": "checkout", "to": "order", "label": "Store fee", "description": 'Save the fee in "shipping_fee".'},
                {"from": "order", "to": "receipt", "label": "Read fee"},
                {"from": "cart", "to": "export", "label": "Send"},
                {"from": "export", "to": "external", "label": "Preview"},
            ],
        }
        findings = [*self.findings, {"id": "receipt", "kind": "verify"}, {"id": "external", "kind": "confirm"}]
        html = ET.fromstring(render_diagram(graph, findings, self.labels))
        core = html.find(".//*[@data-diagram-view='core']")
        full = html.find(".//*[@data-diagram-view='full']")
        self.assertIsNotNone(core)
        self.assertIsNotNone(full)
        self.assertIsNone(core.get("hidden"))
        self.assertIsNotNone(full.get("hidden"))
        self.assertEqual({node.get("data-node") for node in core.findall(".//*[@data-node]")},
                         {"cart", "checkout", "order", "receipt"})
        self.assertEqual(len(full.findall(".//*[@data-node]")), 6)
        ids = [element.get("id") for element in html.iter() if "id" in element.attrib]
        self.assertEqual(len(ids), len(set(ids)))
        edge = core.find(".//*[@data-from='checkout']")
        self.assertEqual(edge.get("data-description"), 'Save the fee in "shipping_fee".')
        self.assertEqual(edge.get("data-connection"), "Checkout → Order DB")
        for view in (core, full):
            marker = view.find(".//{*}svg").get("data-selected-marker")[5:-1]
            self.assertIsNotNone(view.find(f".//*[@id='{marker}']"))

        box = core.find(f".//*[@class='edge-caption'][@data-edge='{edge.get('data-edge')}']/{{*}}rect")
        line_y = int(edge.get("d").split()[1])
        self.assertLessEqual(int(box.get("y")) + int(box.get("height")), line_y - 5)

        explicit = {**graph, "core_nodes": ["cart", "checkout", "order", "receipt", "external"]}
        chosen = ET.fromstring(render_diagram(explicit, findings, self.labels)).find(".//*[@data-diagram-view='core']")
        self.assertIsNotNone(chosen.find(".//*[@data-node='external']"))
        with self.assertRaisesRegex(ValueError, "core_nodes"):
            render_diagram({**graph, "core_nodes": ["cart", "checkout"]}, findings, self.labels)

    def test_core_box_keeps_the_caption_position_of_a_cross_lane_arrow(self):
        self.graph["nodes"] = [self.graph["nodes"][index] for index in (0, 2, 3)]
        self.graph["nodes"][1]["lane"] = "job"
        self.graph["edges"] = [{"from": "route", "to": "write", "label": "Cross-lane event"}]
        rendered = ET.fromstring(render_diagram(self.graph, self.findings, self.labels))
        full = rendered.find(".//*[@data-diagram-view='full']")
        core = rendered.find(".//*[@data-diagram-view='core']")
        plain = full.find(".//{*}g[@class='edge-name']/{*}text")
        boxed = core.find(".//{*}g[@class='edge-caption']/{*}text")
        self.assertEqual(plain.get("y"), boxed.get("y"))


if __name__ == "__main__":
    unittest.main()
