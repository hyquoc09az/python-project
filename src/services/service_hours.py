"""Giờ địa phương, lịch xuất bến (departures.csv) và giá vé tham khảo của tuyến."""
from __future__ import annotations

import bisect
import csv
import json
import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any

from src.services.osm_network import load_osm_routes

DATA = Path(__file__).resolve().parents[2] / "data" / "hcm_transit"
SAMPLE_DATA = DATA.parent / "sample"

# Chiều theo route_id của đồ thị, không theo chỉ số trong nguồn Moovit.
# URL từng chiều trong data/sample/nguon_xe_buyt.json, đối chiếu ngày 13/12/2026.
FEEDERS = {
    "153_DI": ("05:30", "22:30"), "153_VE": ("05:00", "21:45"),
    "154_DI": ("05:05", "22:10"), "154_VE": ("05:05", "22:05"),
    "155_VONG": ("05:00", "22:00"), "156V_VONG": ("05:00", "22:00"),
}

FEEDER_FARES: dict[str, int] = {
    "153_DI": 5000, "153_VE": 5000, "153": 5000,
    "154_DI": 6000, "154_VE": 6000, "154": 6000,
    "155_VONG": 5000, "155": 5000,
    "156V_VONG": 5000, "156V": 5000,
}


def rows(filename):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def ref_key(value):
    s = str(value or "").strip()
    return str(int(s)) if s.isdigit() else s.upper()


def _parse_vnd(raw: str | None) -> int | None:
    if not raw:
        return None
    digits = re.sub(r"[^\d]", "", str(raw))
    if not digits:
        return None
    val = int(digits)
    return val if val >= 0 else None


def _parse_headway_wait(raw: str | None) -> float | None:
    if not raw:
        return None
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(raw))]
    if not nums:
        return None
    return round(sum(nums) / len(nums) / 2.0, 2)


def _parse_op_time(raw: str | None) -> tuple[str, str] | None:
    if not raw:
        return None
    m = re.search(r"(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})", str(raw))
    if not m:
        return None
    start, end = m.groups()
    s_h, s_m = map(int, start.split(":"))
    e_h, e_m = map(int, end.split(":"))
    if 0 <= s_h <= 23 and 0 <= s_m <= 59 and 0 <= e_h <= 23 and 0 <= e_m <= 59:
        return f"{s_h:02d}:{s_m:02d}", f"{e_h:02d}:{e_m:02d}"
    return None


@lru_cache(maxsize=1)
def _route_info_index() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_id: dict[str, dict[str, Any]] = {}
    by_ref: dict[str, dict[str, Any]] = {}
    path = DATA / "route_info.csv"
    if not path.exists():
        return by_id, by_ref
    for r in rows("route_info.csv"):
        info = {
            "route_id": str(r.get("RouteId", "")).strip(),
            "route_no": str(r.get("RouteNo", "")).strip(),
            "fare_vnd": _parse_vnd(r.get("NormalTicket")),
            "wait_min": _parse_headway_wait(r.get("Headway")),
            "window": _parse_op_time(r.get("OperationTime")),
            "route_name": str(r.get("RouteName", "")).strip(),
        }
        if info["route_id"]:
            by_id[info["route_id"]] = info
        if info["route_no"]:
            by_ref[ref_key(info["route_no"])] = info
    return by_id, by_ref


@lru_cache(maxsize=1)
def _metro_fares() -> dict[str, dict[str, dict[str, int]]]:
    path = SAMPLE_DATA / "metro_fares.json"
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        "cash": raw.get("cash", raw.get("cash_vnd", {})),
        "cashless": raw.get("cashless", raw.get("cashless_vnd", {})),
    }


def route_fare_vnd(
    route_code: str,
    payment_method: str = "cashless",
    origin_stop: str | None = None,
    dest_stop: str | None = None,
    route_id: str | None = None,
) -> int | None:
    """Trả về giá vé ước tính (VNĐ) từ bảng vé Metro chính thức và route_info.csv."""
    if route_code == "M1":
        table = _metro_fares().get(payment_method) or _metro_fares().get("cashless") or {}
        if origin_stop and dest_stop and origin_stop in table and dest_stop in table[origin_stop]:
            return int(table[origin_stop][dest_stop])
        return 6000 if payment_method == "cashless" else 7000
    if route_code in FEEDER_FARES:
        return FEEDER_FARES[route_code]
    base = ref_key(route_code.split("_")[0])
    if base in FEEDER_FARES:
        return FEEDER_FARES[base]
    by_id, by_ref = _route_info_index()
    if route_id and str(route_id) in by_id and by_id[str(route_id)]["fare_vnd"] is not None:
        return int(by_id[str(route_id)]["fare_vnd"])
    if base in by_ref and by_ref[base]["fare_vnd"] is not None:
        return int(by_ref[base]["fare_vnd"])
    return None


def route_headway_wait(route_code: str, route_id: str | None = None) -> float | None:
    """Thời gian chờ trung bình (= nửa giãn cách) từ departures.csv hoặc route_info.csv."""
    by_id, by_ref = _route_info_index()
    if route_id and str(route_id) in by_id and by_id[str(route_id)]["wait_min"] is not None:
        return float(by_id[str(route_id)]["wait_min"])
    base = ref_key(route_code.split("_")[0])
    if base in by_ref and by_ref[base]["wait_min"] is not None:
        return float(by_ref[base]["wait_min"])
    return None


@lru_cache(maxsize=1)
def _departures_index() -> dict[tuple[str, str], list[int]]:
    """Nạp 17.570 giờ xuất bến từ departures.csv theo (route_id, TimeTableOut/TimeTableIn)."""
    path = DATA / "departures.csv"
    if not path.exists():
        return {}
    grouped: dict[tuple[str, str], set[int]] = defaultdict(set)
    for r in rows("departures.csv"):
        rid = str(r.get("route_id", "")).strip()
        direction = str(r.get("source_direction", "")).strip()
        sec_str = str(r.get("seconds_since_midnight", "")).strip()
        if rid and direction and sec_str.isdigit():
            grouped[(rid, direction)].add(int(sec_str))
    return {k: sorted(v) for k, v in grouped.items()}


def _sec_to_hhmm(sec: int) -> str:
    sec_norm = sec % 86400
    return f"{sec_norm // 3600:02d}:{(sec_norm % 3600) // 60:02d}"


def has_timetable(route_id: str | None, outbound: bool | None) -> bool:
    if not route_id or outbound is None:
        return False
    direction = "TimeTableOut" if outbound else "TimeTableIn"
    return bool(_departures_index().get((str(route_id), direction)))


def departure_window(route_id: str | None, outbound: bool | None) -> tuple[str, str] | None:
    """Trả về khung giờ xuất bến (chuyến đầu, chuyến cuối) trực tiếp từ departures.csv."""
    if not route_id or outbound is None:
        return None
    direction = "TimeTableOut" if outbound else "TimeTableIn"
    secs = _departures_index().get((str(route_id), direction))
    if not secs:
        return None
    return _sec_to_hhmm(secs[0]), _sec_to_hhmm(secs[-1])


def next_departure_for_stop(
    route_id: str | None,
    outbound: bool | None,
    stop_elapsed_minutes: float,
    arrive_dt: datetime,
    max_wait_minutes: float = 90.0,
) -> tuple[datetime | None, float | None, datetime | None]:
    """
    Tra giờ xe qua trạm gần nhất >= arrive_dt từ departures.csv (giờ xuất bến + elapsed tới trạm).
    Trả về (next_board_dt, wait_minutes, next_service_dt):
    - Nếu còn chuyến trong ngưỡng max_wait_minutes: (board_dt, wait_min, None)
    - Nếu đã hết chuyến hôm nay hoặc quá xa chuyến đầu: (None, None, next_service_dt)
    """
    if not route_id or outbound is None:
        return None, None, None
    direction = "TimeTableOut" if outbound else "TimeTableIn"
    secs = _departures_index().get((str(route_id), direction))
    if not secs:
        return None, None, None

    offset_sec = int(round(max(0.0, stop_elapsed_minutes) * 60))
    day_start = datetime.combine(arrive_dt.date(), time(0, 0), tzinfo=arrive_dt.tzinfo)
    now_sec = int(round((arrive_dt - day_start).total_seconds()))

    # Dịch mốc cần tìm về giờ xuất bến, dùng chung danh sách đã sắp xếp cho mọi trạm.
    threshold = now_sec - offset_sec
    if secs[-1] >= threshold + 86400:
        idx = bisect.bisect_left(secs, threshold + 86400)
        board_dt = day_start + timedelta(seconds=secs[idx] + offset_sec - 86400)
        wait_min = round((board_dt - arrive_dt).total_seconds() / 60.0, 2)
        if wait_min <= max_wait_minutes:
            return board_dt, wait_min, None

    idx = bisect.bisect_left(secs, threshold)
    if idx < len(secs):
        board_dt = day_start + timedelta(seconds=secs[idx] + offset_sec)
        wait_min = round((board_dt - arrive_dt).total_seconds() / 60.0, 2)
        if wait_min <= max_wait_minutes:
            return board_dt, wait_min, None
        return None, None, board_dt

    # Đã hết chuyến hôm nay -> tính chuyến đầu ngày mai
    tomorrow_start = day_start + timedelta(days=1)
    first_tomorrow = tomorrow_start + timedelta(seconds=secs[0] + offset_sec)
    return None, None, first_tomorrow


def latest_departure_for_stop(
    route_id: str | None,
    outbound: bool | None,
    board_elapsed_minutes: float,
    alight_elapsed_minutes: float,
    alight_deadline: datetime,
    max_early_minutes: float = 90.0,
) -> tuple[datetime | None, datetime | None, float | None]:
    """
    Cho chế độ 'Đến trước': tìm chuyến muộn nhất trong departures.csv để kịp xuống tại trạm đích <= alight_deadline.
    Trả về (board_dt, alight_dt, early_margin_minutes) hoặc (None, None, None) nếu không có chuyến hợp lệ.
    """
    if not route_id or outbound is None:
        return None, None, None
    direction = "TimeTableOut" if outbound else "TimeTableIn"
    secs = _departures_index().get((str(route_id), direction))
    if not secs:
        return None, None, None

    board_off = int(round(max(0.0, board_elapsed_minutes) * 60))
    alight_off = int(round(max(0.0, alight_elapsed_minutes) * 60))
    day_start = datetime.combine(alight_deadline.date(), time(0, 0), tzinfo=alight_deadline.tzinfo)
    deadline_sec = int(round((alight_deadline - day_start).total_seconds()))

    # Chuyến muộn nhất còn kịp xuống. Khi chưa có chuyến hôm nay, xét cả tối hôm trước.
    cutoff = deadline_sec - alight_off
    idx = bisect.bisect_right(secs, cutoff)
    if idx:
        origin_sec = secs[idx - 1]
    else:
        idx = bisect.bisect_right(secs, cutoff + 86400)
        if not idx:
            return None, None, None
        origin_sec = secs[idx - 1] - 86400
    best_a_sec = origin_sec + alight_off
    best_b_sec = origin_sec + board_off
    early_min = round((deadline_sec - best_a_sec) / 60.0, 2)
    if early_min > max_early_minutes:
        return None, None, None

    board_dt = day_start + timedelta(seconds=best_b_sec)
    alight_dt = day_start + timedelta(seconds=best_a_sec)
    return board_dt, alight_dt, early_min


@lru_cache(maxsize=1)
def _bus_windows():
    # Giao khoảng khung giờ an toàn giữa OSM và route_info.csv để tránh dữ liệu cũ ở bất kỳ nguồn nào:
    # - Tuyến 01: OSM 05:00-22:00 ∩ route_info 05:00-20:30 => 05:00-20:30
    # - Tuyến 109: OSM 05:30-22:15 ∩ route_info 00:05-23:40 => 05:30-22:15
    spans = defaultdict(list)
    for item in load_osm_routes("bus"):
        match = re.fullmatch(r"Mo-Su (\d\d:\d\d)-(\d\d:\d\d)", item.get("oh") or "", re.I)
        if match and item["ref"]:
            spans[ref_key(item["ref"])].append(match.groups())
    result = {}
    for key, ranges in spans.items():
        start, end = max(x[0] for x in ranges), min(x[1] for x in ranges)
        if start < end or len(set(ranges)) == 1:
            result[key] = (start, end)
    _, by_ref = _route_info_index()
    for key, info in by_ref.items():
        win = info.get("window")
        if not win:
            continue
        if key not in result:
            result[key] = win
        else:
            s_osm, e_osm = result[key]
            s_ri, e_ri = win
            # Nếu cả hai đều là khung giờ trong ngày (không vắt qua nửa đêm), lấy phần giao chặt hơn
            if s_osm < e_osm and s_ri < e_ri:
                s_both, e_both = max(s_osm, s_ri), min(e_osm, e_ri)
                if s_both < e_both:
                    result[key] = (s_both, e_both)
                else:
                    result[key] = win
            else:
                result[key] = win
    return result


@lru_cache(maxsize=1)
def _metro():
    return list(rows("metro_service.csv"))


@lru_cache(maxsize=4096)
def hours(route, day):
    if route == "M1":
        pattern = ("Mon-Thu" if day.weekday() < 4 else "Fri" if day.weekday() == 4 else "Sat-Sun")
        choices = [r for r in _metro() if r["effective_from"] <= day.isoformat()
                   and r["day_pattern"] in (day.isoformat(), pattern)]
        if not choices:
            return None
        row = max(choices, key=lambda r: (r["day_pattern"] == day.isoformat(), r["effective_from"]))
        return row["first_departure"], row["last_departure"]
    return FEEDERS.get(route) or _bus_windows().get(ref_key(route))


def _window_bounds(route: str, moment: datetime) -> tuple[tuple[str, str], datetime, datetime] | None:
    for offset in (0, -1):
        day = moment.date() + timedelta(days=offset)
        window = hours(route, day)
        if not window:
            continue
        start = datetime.combine(day, time.fromisoformat(window[0]), moment.tzinfo)
        end = datetime.combine(day, time.fromisoformat(window[1]), moment.tzinfo)
        if end < start:
            end += timedelta(days=1)
        if start <= moment <= end:
            return window, start, end
    return None


def operating(route, moment):
    bounds = _window_bounds(route, moment)
    return bounds[0] if bounds else None


def next_service_start(route: str, moment: datetime) -> tuple[datetime | None, str | None]:
    """Tìm mốc mở chuyến kế tiếp (hôm nay hoặc ngày hôm sau) khi tuyến đang đóng."""
    for day_offset in (0, 1, 2):
        day = moment.date() + timedelta(days=day_offset)
        window = hours(route, day)
        if not window:
            continue
        start_dt = datetime.combine(day, time.fromisoformat(window[0]), moment.tzinfo)
        if start_dt > moment:
            if day_offset == 0:
                label = f"{window[0]} hôm nay ({day:%d/%m})"
            elif day_offset == 1:
                label = f"{window[0]} ngày mai ({day:%d/%m})"
            else:
                label = f"{window[0]} ngày {day:%d/%m}"
            return start_dt, label
    return None, None


def check_legs(legs, departure):
    """
    Gắn mốc đi, lên xe và đến. Trả lý do kèm giờ mở chuyến kế tiếp nếu có chặng không thể lên xe.
    - Với các tuyến có biểu đồ giờ thực tế trong departures.csv: đối chiếu trực tiếp giờ xe qua trạm,
      chặn tuyệt đối các chuyến đã quá giờ xe cuối cùng.
    - Với tuyến dùng khung giờ (Metro 1, tuyến mẫu): cho phép lên chuyến cuối nếu hành khách đến trạm <= giờ đóng.
    """
    cursor = departure
    for leg in legs:
        leg["start_at"] = cursor
        if leg["mode"] != "walk":
            route = leg["route_code"]
            route_id = leg.get("route_id")
            outbound = leg.get("outbound")
            stop_elapsed = float(leg.get("stop_elapsed_minutes", 0.0))
            title = "Metro số 1" if route == "M1" else "Buýt " + (leg.get("bus_ref") or route)

            if has_timetable(route_id, outbound):
                sched_board, sched_wait, next_dt = next_departure_for_stop(
                    route_id, outbound, stop_elapsed, cursor
                )
                dep_win = departure_window(route_id, outbound) or hours(route, cursor.date())
                origin_dep = (
                    sched_board - timedelta(seconds=round(stop_elapsed * 60))
                    if sched_board is not None
                    else None
                )
                within_window = (
                    origin_dep is not None
                    and (hours(route, origin_dep.date()) is None or operating(route, origin_dep) is not None)
                )
                if sched_board is None or sched_wait is None or not within_window:
                    next_hint = ""
                    if next_dt is not None:
                        day_tag = "hôm nay" if next_dt.date() == cursor.date() else "ngày mai"
                        next_hint = f" Chuyến đầu kế tiếp lúc {next_dt:%H:%M} {day_tag} ({next_dt:%d/%m})."
                    else:
                        _, next_label = next_service_start(route, cursor)
                        if next_label:
                            next_hint = f" Chuyến đầu kế tiếp từ {next_label}."
                    win_txt = f" (xuất bến {dep_win[0]}–{dep_win[1]})" if dep_win else ""
                    return (
                        f"{title} tại {leg['from_stop_name']} không còn chuyến phù hợp lúc {cursor:%H:%M}{win_txt}.{next_hint}"
                    )
                leg["scheduled_board_at"] = sched_board
                leg["scheduled_wait_minutes"] = sched_wait
                leg.update(board_at=sched_board, service_window=dep_win or ("05:00", "20:30"))
            else:
                wait_delta = timedelta(minutes=leg["wait_minutes"])
                candidate_board = cursor + wait_delta
                bounds_at_arrival = _window_bounds(route, cursor)
                bounds_at_board = _window_bounds(route, candidate_board)

                if bounds_at_arrival is not None:
                    window, _start_dt, end_dt = bounds_at_arrival
                    board = min(candidate_board, end_dt)
                elif bounds_at_board is not None:
                    window, start_dt, _end_dt = bounds_at_board
                    board = max(candidate_board, start_dt)
                else:
                    span = hours(route, candidate_board.date())
                    _, next_label = next_service_start(route, cursor)
                    next_hint = f" Chuyến đầu kế tiếp từ {next_label}." if next_label else ""
                    if not span:
                        return f"Chưa có lịch {title} cho ngày {candidate_board:%d/%m}.{next_hint}"
                    return (
                        f"{title} tại {leg['from_stop_name']} dự kiến đón lúc {candidate_board:%H:%M}, "
                        f"ngoài khung {span[0]}–{span[1]}.{next_hint}"
                    )
                leg.update(board_at=board, service_window=window)

        cursor += timedelta(minutes=leg["planned_minutes"])
        leg["end_at"] = cursor
    return None
