"""Chỉ dùng lối nối được trong các trích đoạn OSM đi bộ có sẵn."""
import heapq
import json
from functools import lru_cache
from itertools import groupby

from src.services.service_hours import DATA
from src.services.walking import distance


@lru_cache(maxsize=1)
def _graph():
    graph, points = {}, {}
    features = json.loads((DATA / "walk_sample.geojson").read_text("utf-8"))["features"]
    for feature in features:
        props = feature["properties"]
        tags = props["tags"]
        if tags.get("highway") in {"motorway", "motorway_link", "trunk", "trunk_link"}:
            continue
        if any(tags.get(k) in ("no", "private") for k in ("foot", "access")):
            continue
        coords = feature["geometry"]["coordinates"]
        nodes = props["node_ids"]
        if len(nodes) != len(coords):
            continue
        for node, (lon, lat) in zip(nodes, coords):
            points[node] = (lat, lon)
            graph.setdefault(node, {})
        for u, v in zip(nodes, nodes[1:]):
            graph[u][v] = graph[v][u] = (distance(points[u], points[v]), tags.get("name") or "lối đi")
    return graph, points


def local_guide(leg):
    graph, points = _graph()
    a, b = leg["coordinates"]
    if not points or distance(a, b) < 5:
        return
    start, goal = [min(points, key=lambda k: distance(points[k], p)) for p in (a, b)]
    offsets = [distance(points[start], a), distance(points[goal], b)]
    if max(offsets) > 30 or start == goal:
        return
    queue, costs, parent = [(0, start)], {start: 0}, {}
    while queue:
        total, u = heapq.heappop(queue)
        if u == goal:
            break
        if total != costs[u]:
            continue
        for v, (length, _) in graph[u].items():
            alt = total + length
            if alt < costs.get(v, float("inf")):
                parent[v], costs[v] = u, alt
                heapq.heappush(queue, (alt, v))
    if goal not in parent:
        return
    path = [goal]
    while path[-1] != start:
        path.append(parent[path[-1]])
    path.reverse()
    edges = [graph[u][v] for u, v in zip(path, path[1:])]
    steps = [f"Đi theo {name} khoảng {round(sum(e[0] for e in group))} m."
             for name, group in groupby(edges, key=lambda edge: edge[1])]
    meters = costs[goal] + sum(offsets)
    leg.update(shape=[points[node] for node in path], directions=steps, approximate=False,
               meters=round(meters), planned_minutes=meters / 75, travel_minutes=meters / 75,
               local_sample=True)
