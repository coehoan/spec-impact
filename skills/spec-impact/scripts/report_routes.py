"""Route connectors through the spaces between diagram nodes."""

from collections import Counter, defaultdict
from heapq import heappop, heappush
from itertools import count


CLEARANCE = 5
APPROACH = 19


def _distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _ports(edges):
    groups = defaultdict(list)
    for index, (start, end, _) in enumerate(edges):
        if start.column == end.column:
            sides = (1, -1) if start is end else (1, 1)
        elif start.column < end.column:
            sides = (1, -1)
        else:
            sides = (-1, 1)
        groups[start.id, sides[0]].append((end.center_y, index, 0, start))
        groups[end.id, sides[1]].append((start.center_y, index, 1, end))

    ports = [{} for _ in edges]
    for (_, side), ends in groups.items():
        for order, (_, index, role, node) in enumerate(sorted(ends), 1):
            y = node.y + 5 + (node.height - 10) * order // (len(ends) + 1)
            border = node.x + node.width if side > 0 else node.x
            tip = (border + (5 * side if role else 0), y)
            ports[index][role] = (tip, (border + APPROACH * side, y), side)
    return [(pair[0], pair[1]) for pair in ports]


class _RoutingGrid:
    def __init__(self, nodes, ports, width, height):
        xs, ys = {4, width - 4}, {4, height - 4}
        obstacles = []
        for node in nodes:
            left, right = node.x - CLEARANCE, node.x + node.width + CLEARANCE
            top, bottom = node.y - CLEARANCE, node.y + node.height + CLEARANCE
            obstacles.append((left, top, right, bottom))
            xs.update((left, right))
            ys.update((top, bottom))
        for pair in ports:
            for _, (x, y), _ in pair:
                xs.add(x)
                ys.add(y)
        self.xs, self.ys = sorted(xs), sorted(ys)
        self.x_index = {x: index for index, x in enumerate(self.xs)}
        self.y_index = {y: index for index, y in enumerate(self.ys)}
        self.row_blocks = {
            y: [(left, right) for left, top, right, bottom in obstacles if top < y < bottom]
            for y in self.ys
        }
        self.column_blocks = {
            x: [(top, bottom) for left, top, right, bottom in obstacles if left < x < right]
            for x in self.xs
        }
        self.occupied = Counter()
        self.directions = defaultdict(set)

    def neighbors(self, point):
        x, y = point
        for axis, value, fixed, coords, index, blocks in (
            (0, x, y, self.xs, self.x_index[x], self.row_blocks[y]),
            (1, y, x, self.ys, self.y_index[y], self.column_blocks[x]),
        ):
            for other in coords[max(0, index - 1) : index + 2]:
                if other == value:
                    continue
                low, high = sorted((value, other))
                if any(a < high and b > low for a, b in blocks):
                    continue
                yield ((other, fixed) if axis == 0 else (fixed, other)), axis

    def find(self, start, end, start_side, end_side):
        origin = (start, 0)
        distances = {origin: 0}
        previous = {}
        serial = count()
        queue = [(_distance(start, end), next(serial), 0, origin)]
        while queue:
            _, _, cost, state = heappop(queue)
            point, incoming = state
            if cost != distances[state]:
                continue
            if point == end:
                route = [point]
                while state in previous:
                    state = previous[state]
                    route.append(state[0])
                return list(reversed(route))
            for neighbor, axis in self.neighbors(point):
                dx = neighbor[0] - point[0]
                if point == start and axis == 0 and dx * start_side < 0:
                    continue
                if neighbor == end and axis == 0 and dx * end_side > 0:
                    continue
                segment = tuple(sorted((point, neighbor)))
                length = _distance(point, neighbor)
                step = length + (18 if axis != incoming else 0)
                step += self.occupied[segment] * (2 * length + 16)
                if 1 - axis in self.directions.get(neighbor, ()):
                    step += 14
                next_state = (neighbor, axis)
                next_cost = cost + step
                if next_cost < distances.get(next_state, float("inf")):
                    distances[next_state] = next_cost
                    previous[next_state] = state
                    heappush(queue, (next_cost + _distance(neighbor, end), next(serial), next_cost, next_state))
        return []

    def reserve(self, route):
        for a, b in zip(route, route[1:]):
            self.occupied[tuple(sorted((a, b)))] += 1
            axis = int(a[0] == b[0])
            self.directions[a].add(axis)
            self.directions[b].add(axis)


def _corners(points):
    corners = []
    for point in points:
        if corners and point == corners[-1]:
            continue
        if len(corners) >= 2:
            a, b = corners[-2:]
            if _distance(a, b) + _distance(b, point) == _distance(a, point) and (
                a[0] == b[0] == point[0] or a[1] == b[1] == point[1]
            ):
                corners.pop()
        corners.append(point)
    return corners


def route_edges(nodes, edges, width, height):
    """Return paths in edge order. An empty path signals a tight port that needs a fallback."""
    ports = _ports(edges)
    grid = _RoutingGrid(nodes, ports, width, height)
    paths = []
    for ((start_tip, start, start_side), (end_tip, end, end_side)) in ports:
        middle = grid.find(start, end, start_side, end_side)
        if middle:
            grid.reserve(middle)
        paths.append(_corners([start_tip, *middle, end_tip]) if middle else [])
    return paths


def svg_path(points):
    """Round each right-angle bend and leave straight approaches at the node borders."""
    start, *_, end = points
    commands = [f"M{start[0]} {start[1]}"]
    for a, b, c in zip(points, points[1:], points[2:]):
        radius = min(6, _distance(a, b) // 2, _distance(b, c) // 2)
        ax, ay = (b[i] + radius * ((a[i] > b[i]) - (a[i] < b[i])) for i in (0, 1))
        cx, cy = (b[i] + radius * ((c[i] > b[i]) - (c[i] < b[i])) for i in (0, 1))
        commands.append(f"L{ax} {ay} Q{b[0]} {b[1]} {cx} {cy}")
    commands.append(f"L{end[0]} {end[1]}")
    return " ".join(commands)
