"""Tìm địa chỉ khi người dùng gửi truy vấn và chỉ đường đi bộ qua OSRM foot."""
from __future__ import annotations

import math
import os
import re
import threading
import time
import unicodedata
from functools import lru_cache
from urllib.parse import urlencode, urlsplit

import requests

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


@lru_cache(maxsize=1)
def _places():
    result = []
    for row in rows("stops.csv"):
        if (row.get("Status") or "").strip() != "Đang khai thác":
            continue
        addr = " ".join([row["AddressNo"], row["Street"]]).strip()
        label = " · ".join(filter(None, [row["Name"], addr, row["Zone"]]))
        result.append((normalize(label), "Trạm " + label, (float(row["Lat"]), float(row["Lng"]))))
    return result


def places(query, online=True):
    """Không tự coi một trạm cùng tên là tọa độ của địa chỉ người dùng."""
    query = query.strip()
    match = re.fullmatch(r"(\d{1,2}\.\d+)\s*,\s*(\d{3}\.\d+)", query)
    if match:
        lat, lon = map(float, match.groups())
        if 10 <= lat <= 11.6 and 106 <= lon <= 107.7:
            return [(query, (lat, lon))], None
        return [], "Tọa độ nằm ngoài vùng tìm kiếm TP.HCM."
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
            note = "Chưa kết nối được dịch vụ địa chỉ. Có thể tìm trạm có sẵn hoặc nhập vĩ độ, kinh độ."
    if not found and online and not note:
        note = "Chưa khớp địa chỉ trên bản đồ. Thử thêm phường hoặc chọn trạm gợi ý."
    local = [(label, pt) for text, label, pt in _places() if key in text]
    found.extend(sorted(local, key=lambda item: len(item[0]))[:8])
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
