import re
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/spec-impact/scripts"))
from report_diagram import render_diagram


class DiagramTests(unittest.TestCase):
    labels = {"diagram": "Rule changes", "change": "Change", "verify": "Verify", "confirm": "Confirm"}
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


if __name__ == "__main__":
    unittest.main()
