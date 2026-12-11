"""OpenStreetMap tuyến buýt và Metro, dùng cho tra cứu và hiển thị."""

from __future__ import annotations

import heapq
import json
import math
from collections import defaultdict
from functools import lru_cache
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "osm"
OSM_CREDIT = "© OpenStreetMap contributors"
OSM_LICENSE_URL = "https://www.openstreetmap.org/copyright"


@lru_cache(maxsize=2)
def load_osm_routes(mode: str) -> list[dict]:
    filename = {"bus": "bus_routes.json", "metro": "metro_line_1.json"}[mode]
    with (DATA_DIR / filename).open(encoding="utf-8") as dataset:
        return json.load(dataset)


def geometry_lines(route: dict) -> list[list[tuple[float, float]]]:
    """Đổi GeoJSON [kinh độ, vĩ độ] sang tọa độ [vĩ độ, kinh độ] cho Folium."""
    geometry = route["g"]
    lines = geometry["coordinates"]
    if geometry["type"] == "LineString":
        lines = [lines]
    return [[(lat, lon) for lon, lat in line] for line in lines if len(line) >= 2]


# Xấp xỉ phẳng cục bộ cho khâu ghép với hình học. Không dùng để tính ETA.
METERS_PER_LAT = 111_200
METERS_PER_LON = 109_300
MAX_SHAPE_GAP_M = 220


def _distance(a, b):
    return math.hypot((a[0] - b[0]) * METERS_PER_LAT, (a[1] - b[1]) * METERS_PER_LON)


def _project(point, a, b):
    dy = (b[0] - a[0]) * METERS_PER_LAT
    dx = (b[1] - a[1]) * METERS_PER_LON
    norm = dy * dy + dx * dx
    if not norm:
        return a
    dot = (point[0] - a[0]) * METERS_PER_LAT * dy + (point[1] - a[1]) * METERS_PER_LON * dx
    fraction = min(1.0, max(0.0, dot / norm))
    return (a[0] + fraction * (b[0] - a[0]), a[1] + fraction * (b[1] - a[1]))


def _nearest_segment(point, segments):
    best = None
    for a, b in segments:
        projected = _project(point, a, b)
        gap = _distance(point, projected)
        if best is None or gap < best[0]:
            best = (gap, projected, a, b)
    return best


def _trace_shape(lines, stop_coords):
    segments = [(a, b) for line in lines for a, b in zip(line, line[1:]) if a != b]
    if not segments:
        return None
    # Metadata OSM có thể gồm cả sân ga và nhánh rời. Chọn thành phần liên
    # thông gần đủ các điểm dừng để tránh chiếu mỗi trạm lên một nhánh rời.
    connected = defaultdict(set)
    for a, b in segments:
        connected[a].add(b)
        connected[b].add(a)
    component_ids = {}
    for node in connected:
        if node in component_ids:
            continue
        stack = [node]
        component_ids[node] = node
        while stack:
            for neighbor in connected[stack.pop()]:
                if neighbor not in component_ids:
                    component_ids[neighbor] = node
                    stack.append(neighbor)
    components = defaultdict(list)
    for a, b in segments:
        components[component_ids[a]].append((a, b))

    best = None
    for part in components.values():
        snaps = [_nearest_segment(stop, part) for stop in stop_coords]
        if all(snap[0] <= MAX_SHAPE_GAP_M for snap in snaps):
            distance = sum(snap[0] for snap in snaps)
            if best is None or distance < best[0]:
                best = (distance, part, snaps)
    if best is None:
        return None
    _, segments, snaps = best

    # Chia đoạn tại điểm chiếu để đường đi chỉ sử dụng các cạnh có thật.
    splits = defaultdict(set)
    for _, point, a, b in snaps:
        splits[tuple(sorted((a, b)))].add(point)
    graph = defaultdict(dict)
    for a, b in segments:
        points = [a, *sorted(splits.get(tuple(sorted((a, b))), ()), key=lambda p: _distance(a, p)), b]
        for u, v in zip(points, points[1:]):
            if u != v:
                graph[u][v] = graph[v][u] = _distance(u, v)

    result = [snaps[0][1]]
    for a, b in zip(snaps, snaps[1:]):
        start, goal = a[1], b[1]
        part = _shape_path(graph, start, goal)
        if part is None:
            return None
        result.extend(part[1:])
    if len(result) < 2:
        return None
    return result


def _shape_path(graph, start, goal):
    queue = [(0.0, start)]
    costs = {start: 0.0}
    previous = {}
    while queue:
        cost, node = heapq.heappop(queue)
        if cost != costs[node]:
            continue
        if node == goal:
            path = [goal]
            while path[-1] != start:
                path.append(previous[path[-1]])
            return path[::-1]
        for neighbor, length in graph[node].items():
            new_cost = cost + length
            if new_cost < costs.get(neighbor, math.inf):
                costs[neighbor] = new_cost
                previous[neighbor] = node
                heapq.heappush(queue, (new_cost, neighbor))
    return None


def _matching_bus_variants(variants, stops):
    """Đối chiếu hai đầu chặng với thứ tự trạm của từng quan hệ tuyến."""
    candidates = []
    for route in variants:
        coords = [(lat, lon) for lon, lat, _ in route["s"]]
        if len(coords) < 2:
            continue
        first = min(range(len(coords)), key=lambda i: _distance(stops[0], coords[i]))
        last = min(range(len(coords)), key=lambda i: _distance(stops[-1], coords[i]))
        gaps = (_distance(stops[0], coords[first]), _distance(stops[-1], coords[last]))
        if first < last and max(gaps) <= MAX_SHAPE_GAP_M:
            candidates.append((sum(gaps), route))
    return [route for _, route in sorted(candidates, key=lambda item: item[0])]


def match_leg_geometry(leg: dict) -> list[tuple[float, float]] | None:
    """Cắt đường OSM giữa các ga/trạm. Trả None khi dữ liệu thiếu hoặc lệch vị trí."""
    stops = leg.get("coordinates", [])
    if len(stops) < 2 or len(stops) != len(leg.get("stop_codes", [])):
        return None
    mode = leg.get("mode")
    if mode == "metro" and leg.get("route_code") == "M1":
        reverse = leg["stop_codes"][0] > leg["stop_codes"][-1]
        direction = "Bến xe Suối Tiên" if reverse else "Bến Thành"
        variants = [route for route in load_osm_routes("metro") if route["fr"] == direction]
    elif mode == "bus" and leg.get("bus_ref"):
        routes = [route for route in load_osm_routes("bus") if route["ref"] == leg["bus_ref"]]
        variants = _matching_bus_variants(routes, stops)
    else:
        return None
    for route in variants:
        shape = _trace_shape(geometry_lines(route), stops)
        if shape:
            return shape
    return None
