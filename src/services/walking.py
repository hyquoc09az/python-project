"""Tìm địa chỉ khi người dùng gửi truy vấn và chỉ đường đi bộ qua OSRM foot."""
from __future__ import annotations

import json
import math
import os
import re
import threading
import time
import unicodedata
from functools import lru_cache
from urllib.parse import urlencode, urlsplit

import requests

from src.data_catalog import SAMPLE_DIR
from src.services.service_hours import rows

GEOCODER = os.getenv("GEOCODER_URL", "https://photon.komoot.io/api/")
FOOT = os.getenv("FOOT_URL", "https://routing.openstreetmap.de/routed-foot").rstrip("/")
HEADERS = {"User-Agent": "SaiGonDiChuyenXanh/1.1 (+https://github.com/hyquoc09az/python-project)"}


class _MapService:
    """Giới hạn tần suất và tái sử dụng kết nối riêng cho từng máy chủ."""

    def __init__(self):
        self.lock = threading.Lock()
        self.session = requests.Session()
        self.last = 0.0
        self.retry_at = 0.0


@lru_cache(maxsize=4)
def _service(host):
    return _MapService()


class MapUnavailable(Exception):
    pass


@lru_cache(maxsize=256)
def _get(url, params):
    service = _service(urlsplit(url).netloc)
    # Tránh chờ lần lượt tất cả các chặng khi dịch vụ bị treo hoặc quá tải.
    if not service.lock.acquire(timeout=3):
        raise MapUnavailable
    try:
        now = time.monotonic()
        if now < service.retry_at:
            raise MapUnavailable
        time.sleep(max(0, service.last + 1.05 - now))
        service.last = time.monotonic()
        try:
            reply = service.session.get(url, params=dict(params), headers=HEADERS, timeout=(2, 4))
            reply.raise_for_status()
            return reply.json()
        except (requests.RequestException, ValueError) as exc:
            # Lỗi riêng một tọa độ (400/404) không được chặn các chặng khác.
            response = getattr(exc, "response", None)
            if response is None or response.status_code in (408, 429) or response.status_code >= 500:
                service.retry_at = time.monotonic() + 30
            raise MapUnavailable from exc
        finally:
            service.session.cookies.clear()
    finally:
        service.lock.release()


def distance(a, b):
    return math.hypot((a[0] - b[0]) * 111200, (a[1] - b[1]) * 109300)


def normalize(value):
    text = unicodedata.normalize("NFD", value.lower().replace("đ", "d"))
    return " ".join(re.findall("[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))


_POPULAR_LANDMARKS: tuple[tuple[str, tuple[float, float]], ...] = (
    ("Chợ Bến Thành · Quận 1", (10.7725, 106.6980)),
    ("Dinh Độc Lập · Quận 1", (10.7770, 106.6953)),
    ("Nhà thờ Đức Bà · Quận 1", (10.7798, 106.6990)),
    ("Phố đi bộ Nguyễn Huệ · Quận 1", (10.7739, 106.7037)),
    ("Bệnh viện Chợ Rẫy · 201B Nguyễn Chí Thanh · Quận 5", (10.7576, 106.6596)),
    ("Bệnh viện Đại học Y Dược · 215 Hồng Bàng · Quận 5", (10.7554, 106.6644)),
    ("Bệnh viện Nhân dân 115 · 527 Sư Vạn Hạnh · Quận 10", (10.7725, 106.6656)),
    ("Bệnh viện Từ Dũ · 284 Cống Quỳnh · Quận 1", (10.7688, 106.6860)),
    ("Bệnh viện Ung Bướu · Quận Bình Thạnh", (10.8037, 106.6941)),
    ("Sân bay Tân Sơn Nhất · Quận Tân Bình", (10.8188, 106.6588)),
    ("Bến xe Miền Đông mới · TP Thủ Đức", (10.8795, 106.8141)),
    ("Bến xe Miền Tây · Quận Bình Tân", (10.7412, 106.6186)),
    ("Landmark 81 · Vinhomes Central Park · Bình Thạnh", (10.7950, 106.7218)),
    ("Bến tàu thủy Bình An · TP Thủ Đức", (10.7916, 106.7289)),
)


@lru_cache(maxsize=1)
def _places():
    result: list[tuple[str, str, tuple[float, float], int]] = []
    # 1. 14 ga Metro số 1 (ưu tiên cao khi tìm theo tên ga)
    metro_path = SAMPLE_DIR / "metro_14_ga.geojson"
    if metro_path.exists():
        try:
            metro_data = json.loads(metro_path.read_text(encoding="utf-8"))
            for feat in metro_data.get("features", []):
                props = feat.get("properties", {})
                coords = feat.get("geometry", {}).get("coordinates", [])
                name = str(props.get("name") or "").strip()
                if name and len(coords) >= 2:
                    label = f"Ga Metro {name} · Tuyến Metro số 1"
                    result.append((normalize(label), label, (float(coords[1]), float(coords[0])), 0))
        except (OSError, ValueError, TypeError):
            pass

    # 2. Địa danh, bệnh viện, bến xe phổ biến tại TP.HCM
    for label, pt in _POPULAR_LANDMARKS:
        result.append((normalize(label), label, pt, 1))

    # 3. Các trạm xe buýt đang khai thác
    for row in rows("stops.csv"):
        if (row.get("Status") or "").strip() != "Đang khai thác":
            continue
        addr = " ".join([row["AddressNo"], row["Street"]]).strip()
        label = " · ".join(filter(None, [row["Name"], addr, row["Zone"]]))
        result.append((normalize(label), "Trạm " + label, (float(row["Lat"]), float(row["Lng"])), 2))
    return result


def _match_local_places(key: str, limit: int = 8) -> list[tuple[str, tuple[float, float]]]:
    """Ưu tiên khớp nguyên cụm từ (tránh 'An Phú' khớp nhầm 'Tân Phú') và ưu tiên ga Metro / địa danh."""
    boundary_hits: list[tuple[tuple[int, int, int], str, tuple[float, float]]] = []
    substr_hits: list[tuple[tuple[int, int, int], str, tuple[float, float]]] = []
    padded_key = f" {key} "
    for text, label, pt, priority in _places():
        padded_text = f" {text} "
        if padded_key in padded_text:
            pos = padded_text.find(padded_key)
            boundary_hits.append(((0 if pos == 0 else 1, priority, len(label)), label, pt))
        elif key in text:
            substr_hits.append(((2, priority, len(label)), label, pt))
    ranked = boundary_hits if boundary_hits else substr_hits
    ranked.sort(key=lambda item: item[0])
    return [(label, pt) for _, label, pt in ranked[:limit]]


def describe_point(lat: float, lon: float) -> str:
    """Mô tả dễ hiểu một tọa độ trên bản đồ dựa trên trạm hoặc địa danh gần nhất."""
    best_label = None
    best_dist = float("inf")
    pt = (float(lat), float(lon))
    for _, label, cand_pt, priority in _places():
        d = distance(pt, cand_pt)
        # Ưu tiên nhẹ địa danh / ga Metro khi khoảng cách gần tương đương
        score = d + priority * 25.0
        if score < best_dist:
            best_dist = score
            best_label = (label, d)
    if best_label is not None and best_label[1] <= 1200:
        short_name = best_label[0].split(" · ")[0].strip()
        meters = max(10, round(best_label[1] / 10) * 10)
        return f"Gần {short_name} (~{meters} m)"
    return f"Vị trí trên bản đồ ({lat:.4f}, {lon:.4f})"


def places(query, online=True):
    """Không tự coi một trạm cùng tên là tọa độ của địa chỉ người dùng."""
    query = query.strip()
    match = re.fullmatch(r"(\d{1,2}\.\d+)\s*,\s*(\d{3}\.\d+)", query)
    if match:
        lat, lon = map(float, match.groups())
        if 10 <= lat <= 11.6 and 106 <= lon <= 107.7:
            return [(query, (lat, lon))], None
        return [], "Vị trí này nằm ngoài khu vực TP.HCM."
    key = normalize(query)
    if len(key) < 3:
        return [], "Nhập ít nhất 3 ký tự để tìm địa điểm."
    found, note = [], None
    if online:
        try:
            records = _get(GEOCODER, (("q", query), ("lang", "default"), ("bbox", "106.35,10.35,107.05,11.16"),
                                      ("lat", "10.78"), ("lon", "106.69"), ("limit", 6)))
            for item in records["features"]:
                lon, lat = item["geometry"]["coordinates"]
                props = item["properties"]
                street = " ".join(str(props.get(k) or "") for k in ("housenumber", "street")).strip()
                parts = [props.get("name"), street, props.get("district"), props.get("city"), props.get("state")]
                label = ", ".join(dict.fromkeys(str(v) for v in parts if v))
                if label and 10 <= lat <= 11.6 and 106 <= lon <= 107.7:
                    found.append((label, (lat, lon)))
        except (MapUnavailable, TypeError, ValueError, KeyError):
            note = "Chưa kết nối được bản đồ trực tuyến. Đang tìm theo các ga Metro, trạm xe buýt và địa danh có sẵn."
    if not found and online and not note:
        note = "Chưa khớp địa chỉ trên bản đồ. Thử thêm tên quận/phường hoặc chọn ga Metro, trạm gợi ý."
    found.extend(_match_local_places(key, limit=8))
    return list(dict.fromkeys(found)), note


def _coords(points):
    return ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)


def nearest(point, candidates, reverse=False, online=True):
    """So sánh quãng đi bộ của một nhóm trạm lân cận bằng một truy vấn ma trận."""
    options = sorted((distance(point, pt), code, pt) for code, pt in candidates)
    options = [x for x in options[:12] if x[0] <= 1500]
    if not options:
        return [], False
    if online:
        url = FOOT + "/table/v1/driving/" + _coords([point] + [x[2] for x in options])
        try:
            matrix = _get(url, (("destinations" if reverse else "sources", "0"),
                                ("annotations", "distance,duration")))
            if matrix["code"] != "Ok":
                raise MapUnavailable
            def values(name):
                arr = matrix[name]
                return [r[0] for r in arr[1:]] if reverse else arr[0][1:]
            result = []
            for (straight, code, _), meters, seconds in zip(options, values("distances"), values("durations"), strict=True):
                if meters is not None and seconds is not None and meters <= 2000 and meters + 90 >= straight:
                    result.append((meters, code, seconds / 60))
            return sorted(result), True
        except (KeyError, TypeError, IndexError, ValueError, MapUnavailable):
            pass
    return [(d, code, d * 1.3 / 75) for d, code, _ in options], False


def navigation_url(a, b):
    return "https://www.google.com/maps/dir/?" + urlencode({
        "api": 1, "origin": f"{a[0]},{a[1]}", "destination": f"{b[0]},{b[1]}", "travelmode": "walking"
    })


def _instruction(step):
    maneuver = step["maneuver"]
    kind = maneuver["type"]
    if kind == "arrive":
        return "Đến điểm cuối chặng đi bộ."
    action = {"depart": "Bắt đầu đi", "roundabout": "Qua vòng xoay", "continue": "Đi tiếp",
              "fork": "Theo nhánh", "end of road": "Cuối đường, rẽ", "turn": "Rẽ"}.get(kind, "Đi tiếp")
    direction = {"left": "trái", "right": "phải", "sharp right": "gấp bên phải",
                 "sharp left": "gấp bên trái", "slight left": "chếch trái", "slight right": "chếch phải",
                 "straight": "thẳng", "uturn": "quay lại"}.get(maneuver.get("modifier"), "")
    if direction == "thẳng":
        action = "Đi"
    if direction == "quay lại":
        action, direction = "Quay lại", ""
    road = " theo " + step["name"] if step.get("name") else ""
    return f"{action} {direction}{road} · {round(step['distance'])} m".replace("  ", " ")


def guide(leg):
    """Chỉ gắn đường thật khi cả hai đầu khớp lối đi bộ."""
    a, b = leg["coordinates"]
    if distance(a, b) < 5:
        leg["directions"] = ["Bạn đã ở sát điểm đến của chặng này."]
        return
    try:
        data = _get(FOOT + "/route/v1/driving/" + _coords([a, b]),
                    (("overview", "full"), ("geometries", "geojson"), ("steps", "true")))
        route = data["routes"][0]
        points = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
        if len(points) < 2 or max(distance(a, points[0]), distance(b, points[-1])) > 85:
            return
        steps = [_instruction(s) for s in route["legs"][0]["steps"]]
        minutes = round(route["duration"] / 60, 2)
        leg.update(shape=points, directions=steps, meters=round(route["distance"]),
                   planned_minutes=minutes, travel_minutes=minutes, approximate=False)
    except (MapUnavailable, KeyError, IndexError, ValueError, TypeError):
        return
