"""Tìm đường đa tiêu chí theo chiều tuyến (119+ tuyến buýt + Metro 1 + đi bộ), lọc trạm đang khai thác."""
from __future__ import annotations

import hashlib
import heapq
import json
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from typing import Any

from src.services.local_walk import local_guide
from src.services.osm_network import load_osm_routes
from src.services.service_hours import (
    DATA,
    check_legs,
    has_timetable,
    hours,
    latest_departure_for_stop,
    next_departure_for_stop,
    next_service_start,
    operating,
    ref_key,
    route_fare_vnd,
    route_headway_wait,
    rows,
)
from src.services.walking import distance, guide, nearest

ACTIVE_STOP_STATUS = "Đang khai thác"

CITY_CRITERION_LABELS: dict[str, str] = {
    "time": "⚡ Nhanh nhất",
    "fare": "💰 Tiết kiệm nhất",
    "transfers": "🔄 Ít chuyển tuyến",
    "walk": "🚶 Ít đi bộ nhất",
}


@dataclass
class Line:
    code: str
    stops: list
    elapsed: list
    wait: float
    direction: str
    shape: list | None = None
    route_id: str | None = None
    outbound: bool | None = None
    fare_vnd: int | None = None


@lru_cache(maxsize=1)
def network():
    points, names, lines = {}, {}, []
    active_stops: set[str] = set()
    for row in rows("stops.csv"):
        code = row["StopId"]
        points[code] = float(row["Lat"]), float(row["Lng"])
        names[code] = row["Name"]
        if (row.get("Status") or "").strip() == ACTIVE_STOP_STATUS:
            active_stops.add(code)

    sequences = defaultdict(list)
    for row in rows("stop_sequence.csv"):
        sequences[row["route_id"], row["variant_id"]].append((int(row["sequence"]), row["stop_id"]))

    shapes = {}
    with (DATA / "route_shapes.ndjson").open(encoding="utf8") as f:
        for raw in f:
            item = json.loads(raw)
            shapes[str(item["RouteId"]), str(item["RouteVarId"])] = list(zip(item["lat"], item["lng"]))

    intervals = {}
    for r in load_osm_routes("bus"):
        if r["ref"] and r.get("iv"):
            intervals[ref_key(r["ref"])] = sum(r["iv"]) / len(r["iv"]) / 2

    for item in rows("variants.csv"):
        key = item["RouteId"], item["RouteVarId"]
        ids = [s for _, s in sorted(sequences[key])]
        if len(ids) < 2:
            continue
        # Phân bổ thời gian toàn lượt theo chiều dài từng đoạn, có thời gian dừng.
        lengths = [0.0]
        for a, b in zip(ids, ids[1:]):
            lengths.append(lengths[-1] + 90 + distance(points[a], points[b]))
        elapsed = [v / lengths[-1] * int(item["RunningTime"]) for v in lengths]
        no = item["RouteNo"]
        wait = intervals.get(ref_key(no)) or route_headway_wait(no, item["RouteId"]) or 8.0
        outbound = str(item.get("Outbound", "")).strip().lower() == "true"
        fare = route_fare_vnd(no, route_id=item["RouteId"])
        lines.append(
            Line(
                code=no,
                stops=ids,
                elapsed=elapsed,
                wait=float(wait),
                direction=item["EndStop"],
                shape=shapes.get(key),
                route_id=str(item["RouteId"]),
                outbound=outbound,
                fare_vnd=fare,
            )
        )

    sample = json.loads((DATA.parent / "sample/do_thi_da_phuong_thuc.json").read_text("utf8"))
    for node in sample["nodes"]:
        points[node["id"]] = node["lat"], node["lon"]
        names[node["id"]] = node["name"]
        active_stops.add(node["id"])
    for code, route in sample["routes"].items():
        edges = [e for e in sample["edges"] if e.get("route_id") == code]
        groups = [edges] if code != "M1" else [
            sorted([e for e in edges if (e["from"] > e["to"]) == reverse],
                   key=lambda e: e["from"], reverse=reverse) for reverse in (False, True)
        ]
        for group in groups:
            if not group:
                continue
            ids, elapsed = [group[0]["from"]], [0.0]
            for edge in group:
                if ids[-1] != edge["from"]:
                    raise ValueError(f"Thứ tự trạm bị gián đoạn trên {code}")
                ids.append(edge["to"])
                elapsed.append(elapsed[-1] + edge["minutes"])
            lines.append(
                Line(
                    code=code,
                    stops=ids,
                    elapsed=elapsed,
                    wait=float(route["wait_min"]),
                    direction=names[ids[-1]],
                    fare_vnd=route.get("flat_fare_vnd"),
                )
            )

    by_stop, grid = defaultdict(list), defaultdict(list)
    for idx, line in enumerate(lines):
        for pos, code in enumerate(line.stops):
            # Chỉ đưa trạm đang khai thác vào chỉ mục lên/xuống/chuyển tuyến
            if code in active_stops:
                by_stop[code].append((idx, pos))
    for code in by_stop:
        grid[_cell(points[code])].append(code)
    return points, names, lines, by_stop, grid


def all_city_route_codes() -> list[str]:
    """Danh sách toàn bộ mã tuyến đang có trên mạng lưới TP.HCM (phục vụ đồng bộ bộ lọc)."""
    _, _, lines, _, _ = network()
    return sorted({line.code for line in lines if line.code})


def _cell(point):
    return int(point[0] * 400), int(point[1] * 400)


@lru_cache(maxsize=5000)
def connections(code):
    points, _, _, _, grid = network()
    a, b = _cell(points[code])
    result = []
    for x in range(a - 1, a + 2):
        for y in range(b - 1, b + 2):
            for other in grid.get((x, y), ()):
                d = distance(points[code], points[other])
                if d <= 220:
                    result.append((other, d * 1.3 / 75))
    return result


def _line_operates_at_stop(line: Line, pos: int, moment) -> bool:
    if has_timetable(line.route_id, line.outbound):
        board_dt, _, _ = next_departure_for_stop(line.route_id, line.outbound, line.elapsed[pos], moment)
        if board_dt is None:
            return False
        origin_dep = board_dt - timedelta(seconds=round(line.elapsed[pos] * 60))
        if hours(line.code, origin_dep.date()) is not None and not operating(line.code, origin_dep):
            return False
        return True
    return bool(operating(line.code, moment))


def active_routes(code, moment):
    _, _, lines, by_stop, _ = network()
    return sorted({lines[i].code.split("_")[0] for i, j in by_stop[code]
                   if j < len(lines[i].stops) - 1 and _line_operates_at_stop(lines[i], j, moment)})


def next_opening_hint(point, moment) -> str | None:
    """Tìm giờ mở chuyến sớm nhất kế tiếp của các tuyến gần vị trí khi hiện tại đã hết chuyến."""
    points, _, lines, by_stop, _ = network()
    candidates = []
    seen_routes: set[tuple] = set()
    for code, entries in by_stop.items():
        if distance(point, points[code]) > 1500:
            continue
        for idx, pos in entries:
            line = lines[idx]
            if pos >= len(line.stops) - 1:
                continue
            key = (line.code, line.route_id, line.outbound)
            if key in seen_routes:
                continue
            seen_routes.add(key)
            title = "Metro số 1" if line.code == "M1" else f"Buýt {line.code.split('_')[0]}"
            if has_timetable(line.route_id, line.outbound):
                board_dt, _, next_dt = next_departure_for_stop(line.route_id, line.outbound, line.elapsed[pos], moment)
                dt_open = board_dt or next_dt
                if dt_open and dt_open > moment:
                    day_tag = "hôm nay" if dt_open.date() == moment.date() else "ngày mai"
                    candidates.append((dt_open, f"{title} có chuyến lúc {dt_open:%H:%M} {day_tag} ({dt_open:%d/%m})"))
            else:
                dt_open, label = next_service_start(line.code, moment)
                if dt_open and label:
                    candidates.append((dt_open, f"{title} mở lại lúc {label}"))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0])
    return candidates[0][1]


def nearby(point, moment, reverse=False, online=True, by_date=False):
    points, names, lines, by_stop, _ = network()
    day = moment.date()
    available = {}
    for code, stop_entries in by_stop.items():
        if distance(point, points[code]) > 1500:
            continue
        routes = set()
        for idx, pos in stop_entries:
            line = lines[idx]
            if reverse:
                if pos <= 0:
                    continue
            else:
                if pos >= len(line.stops) - 1:
                    continue
            if by_date:
                ok = has_timetable(line.route_id, line.outbound) or bool(hours(line.code, day))
            else:
                ok = _line_operates_at_stop(line, pos, moment)
            if ok:
                routes.add(line.code.split("_")[0])
        if routes:
            available[code] = sorted(routes)
    options, measured = nearest(point, ((c, points[c]) for c in available), reverse, online)
    return [dict(code=c, name=names[c], point=points[c], routes=available[c],
                 meters=round(d), minutes=m, approximate=not measured) for d, c, m in options]


def _leg_fare(line: Line, origin_code: str, dest_code: str, payment_method: str) -> int:
    if line.code == "M1":
        val = route_fare_vnd("M1", payment_method=payment_method, origin_stop=origin_code, dest_stop=dest_code)
        return val if val is not None else 6000
    if line.fare_vnd is not None:
        return int(line.fare_vnd)
    val = route_fare_vnd(line.code, payment_method=payment_method, route_id=line.route_id)
    return int(val) if val is not None else 6000


@lru_cache(maxsize=512)
def _base_route(code: str) -> str:
    return ref_key(code.split("_")[0])


def _path(
    start,
    goal,
    moment,
    backwards,
    criterion: str = "time",
    payment_method: str = "cashless",
    max_transfers: int = 3,
):
    """
    Dijkstra đa tiêu chí trên mạng lưới TP.HCM (thời gian / giá vé / ít chuyển tuyến / ít đi bộ).
    - Đối chiếu trực tiếp giờ xuất bến thực tế từ departures.csv (không gợi ý tuyến đã hết xe).
    - Tránh lên lại cùng tuyến gốc vừa xuống (chống chuyển tuyến lòng vòng).
    - Chỉ cho phép lên/xuống/chuyển tại trạm đang khai thác.
    """
    _, _, lines, by_stop, _ = network()
    origins, ends = (goal, start) if backwards else (start, goal)
    sign = -1 if backwards else 1
    last = {s["code"]: s["minutes"] for s in ends}
    # Khi không thể chuyển thêm, chỉ xét những vị trí thực sự dẫn tới đích.
    finish_positions = defaultdict(list)
    for code in last:
        for idx, pos in by_stop.get(code, ()):
            finish_positions[idx].append(pos)
    for positions in finish_positions.values():
        positions.sort(reverse=backwards)
    expanded = {}
    transfers_seen = {}
    minimize_walk = criterion == "walk"

    def _objective(total_min: float, fare: int, transfers: int, walk_min: float):
        if criterion == "fare":
            return (fare, round(total_min, 4), transfers)
        if criterion == "transfers":
            return (transfers, round(total_min, 4), fare)
        if criterion == "walk":
            return (round(walk_min, 4), round(total_min, 4), transfers)
        # "time": thêm hệ số nhỏ 1.5p cho mỗi lần chuyển để tránh đổi tuyến lòng vòng vì chênh lệch vài giây
        return (round(total_min + transfers * 1.5, 4), transfers, fare)

    # State: (stop_code, last_base_route) -> tránh lặp cùng tuyến và cho phép phân nhánh chuyển tuyến chuẩn
    heap = []
    costs: dict[tuple[str, str], tuple] = {}
    parent: dict[tuple[str, str], tuple] = {}
    for s in origins:
        code = s["code"]
        walk_m = float(s["minutes"])
        state = (code, "")
        obj = _objective(walk_m, 0, 0, walk_m)
        if state not in costs or obj < costs[state]:
            costs[state] = obj
            heapq.heappush(heap, (obj, walk_m, 0, 0, walk_m, code, ""))

    best_obj = None
    best_answer = None

    while heap:
        obj, cur_min, cur_fare, cur_tr, cur_walk, u, prev_base = heapq.heappop(heap)
        state = (u, prev_base)
        if obj != costs.get(state):
            continue
        if best_obj is not None and obj >= best_obj:
            break  # Các phần tử còn lại trong heap đều không thể cải thiện kết quả.
        next_tr = cur_tr + (1 if prev_base else 0)
        if next_tr > max_transfers:
            continue
        at_stop = moment + timedelta(minutes=sign * cur_min)
        can_transfer = next_tr < max_transfers and (
            best_obj is None or _objective(cur_min, cur_fare, next_tr + 1, cur_walk) < best_obj
        )

        for idx, pos in by_stop[u]:
            if not can_transfer and idx not in finish_positions:
                continue
            line = lines[idx]
            cur_base = _base_route(line.code)
            # Không lên lại ngay đúng tuyến gốc vừa xuống (tránh đi vòng/lặp vô lý)
            if prev_base and cur_base == prev_base:
                continue

            uses_tt = has_timetable(line.route_id, line.outbound)
            wait_here = line.wait
            if uses_tt:
                # Chuyến muộn nhất kịp xuống tại pos không phụ thuộc trạm lên j.
                if backwards:
                    origin_dep, _, wait_here = latest_departure_for_stop(
                        line.route_id, line.outbound, 0, line.elapsed[pos], at_stop
                    )
                else:
                    board_dt, wait_here, _ = next_departure_for_stop(
                        line.route_id, line.outbound, line.elapsed[pos], at_stop
                    )
                    origin_dep = board_dt - timedelta(seconds=round(line.elapsed[pos] * 60)) if board_dt else None
                if origin_dep is None or wait_here is None:
                    continue
                if hours(line.code, origin_dep.date()) is not None and not operating(line.code, origin_dep):
                    continue
            elif not backwards and not (
                operating(line.code, at_stop) or operating(line.code, at_stop + timedelta(minutes=line.wait))
            ):
                continue

            # Hai trạng thái tới cùng vị trí của cùng lượt tuyến có cùng các chặng sau.
            # Tổng thời gian đã gồm đi bộ. Chỉ so sánh riêng nó khi tìm đường ít đi bộ.
            ready = cur_min + wait_here
            key = (idx, pos)
            prior = expanded.get(key)
            if (prior and (uses_tt or not backwards) and prior[0] <= ready
                    and prior[1] <= cur_fare and prior[2] <= next_tr
                    and (not minimize_walk or prior[3] <= cur_walk)):
                continue
            expanded[key] = (ready, cur_fare, next_tr, cur_walk)
            flat_fare = _leg_fare(line, u, u, payment_method) if line.code != "M1" else None

            targets = (range(pos + sign, -1 if backwards else len(line.stops), sign)
                       if can_transfer else finish_positions[idx])
            for j in targets:
                if not can_transfer and (j - pos) * sign <= 0:
                    continue
                v = line.stops[j]
                if v not in by_stop or v == u:
                    continue
                travel = abs(line.elapsed[j] - line.elapsed[pos])
                if backwards and not uses_tt:
                    board_at = moment - timedelta(minutes=cur_min + travel)
                    if not operating(line.code, board_at):
                        continue

                new_min = ready + travel
                a_idx, b_idx = (j, pos) if backwards else (pos, j)
                seg_fare = flat_fare if flat_fare is not None else _leg_fare(
                    line, line.stops[a_idx], line.stops[b_idx], payment_method
                )
                new_fare = cur_fare + seg_fare
                section = (idx, a_idx, b_idx)

                if v in last:
                    end_walk = float(last[v])
                    fin_obj = _objective(new_min + end_walk, new_fare, next_tr, cur_walk + end_walk)
                    if best_obj is None or fin_obj < best_obj:
                        best_obj = fin_obj
                        best_answer = (state, section)

                if can_transfer:
                    # Cùng trạm xuống và tuyến trước: nếu đã tới với chi phí thấp hơn,
                    # chỉ cần xét lại trạm bị bỏ qua bởi điều kiện dest == u lần trước.
                    transfer_key = (v, cur_base)
                    previous = transfers_seen.get(transfer_key)
                    only_dest = None
                    if (previous and previous[0] <= new_min and previous[1] <= new_fare
                            and previous[2] <= next_tr and (not minimize_walk or previous[3] <= cur_walk)):
                        only_dest = previous[4]
                        if only_dest == u:
                            continue
                    else:
                        transfers_seen[transfer_key] = (new_min, new_fare, next_tr, cur_walk, u)
                    for dest, walk in connections(v):
                        if dest == u or (only_dest is not None and dest != only_dest):
                            continue
                        nxt_state = (dest, cur_base)
                        nxt_min = new_min + walk
                        nxt_walk = cur_walk + walk
                        nxt_obj = _objective(nxt_min, new_fare, next_tr, nxt_walk)
                        if best_obj is not None and nxt_obj >= best_obj:
                            continue
                        if nxt_state not in costs or nxt_obj < costs[nxt_state]:
                            costs[nxt_state] = nxt_obj
                            parent[nxt_state] = (state, section)
                            heapq.heappush(heap, (nxt_obj, nxt_min, new_fare, next_tr, nxt_walk, dest, cur_base))

    sections = []
    ans = best_answer
    while ans:
        prev_state, section = ans
        sections.append(section)
        ans = parent.get(prev_state)
    return sections if backwards else sections[::-1]


@lru_cache(maxsize=256)
def _cached_sections(starts, ends, moment, backwards, criterion, payment_method):
    """Chỉ lưu chỉ số tuyến/trạm. Tạo lại từng chặng và hướng dẫn cho mỗi hành trình."""
    return tuple(_path(
        [{"code": code, "minutes": minutes} for code, minutes in starts],
        [{"code": code, "minutes": minutes} for code, minutes in ends],
        moment, backwards, criterion=criterion, payment_method=payment_method,
    ))


def segment_shape(line, a, b, points):
    if not line.shape:
        return None
    # Đối chiếu lần lượt để xử lý tuyến vòng có trạm xuất hiện nhiều lần.
    indices, pos = [], 0
    for code in line.stops[:b + 1]:
        idx = min(range(pos, len(line.shape)), key=lambda i: distance(line.shape[i], points[code]))
        if distance(line.shape[idx], points[code]) > 130:
            return None
        indices.append(idx)
        pos = idx
    if indices[a] == indices[b]:
        return None
    return line.shape[indices[a]:indices[b] + 1]


def walk_leg(a, b, minutes=None, online=True):
    label, src, p = a
    name, dst, q = b
    d = distance(p, q)
    minutes = d * 1.3 / 75 if minutes is None else minutes
    leg = dict(mode="walk", route_code=None, stop_codes=[src, dst], stop_names=[label, name],
               from_stop_code=src, to_stop_code=dst, from_stop_name=label, to_stop_name=name,
               coordinates=[p, q], planned_minutes=minutes, wait_minutes=0, travel_minutes=minutes,
               planned_fare_vnd=0, meters=round(d), approximate=True, leg_order=1)
    if online:
        guide(leg)
    if not leg.get("shape"):
        local_guide(leg)
    return leg


def _build_direct_walk_option(origin, destination, moment, backwards, online):
    leg = walk_leg(
        (origin[0][:110], "A", origin[1]),
        (destination[0][:110], "B", destination[1]),
        online=online,
    )
    leg["leg_order"] = 1
    minutes = float(leg["planned_minutes"])
    departure = moment - timedelta(minutes=minutes) if backwards else moment
    check_legs([leg], departure)
    sig = hashlib.sha256(repr((origin, destination, "DIRECT_WALK")).encode()).hexdigest()
    return dict(
        legs=[leg],
        minutes=round(minutes, 2),
        transfers=0,
        walk_meters=int(leg.get("meters", round(distance(origin[1], destination[1])))),
        path=["A", "B"],
        criteria=["time", "fare", "transfers"],
        labels=[CITY_CRITERION_LABELS["time"], CITY_CRITERION_LABELS["fare"], "🚶 Đi bộ thẳng"],
        merged_label="🚶 Đi bộ thẳng (gần nhất · 0 đ)",
        route_signature="city_walk:" + sig,
        primary_route_code=None,
        fare_vnd=0,
        departure=departure,
        is_direct_walk=True,
    )


def _materialize_sections(origin, destination, start, goal, sections, moment, backwards, online, payment_method):
    points, names, lines, _, _ = network()
    legs = []
    prev = origin[0][:110], "A", origin[1]
    for i, (idx, a, b) in enumerate(sections):
        line = lines[idx]
        ids = line.stops[a:b + 1]
        first, last = ids[0], ids[-1]
        if prev[1] != first:
            walk = next((s["minutes"] for s in start if s["code"] == first), None) if not i else None
            w_leg = walk_leg(prev, (names[first], first, points[first]), walk, online)
            # Kiểm tra rào cản (sông / đường lớn): nếu 2 trạm chuyển tuyến cách thẳng <= 220m nhưng đường đi bộ thật > 750m
            if i > 0 and not w_leg["approximate"] and w_leg["meters"] > 750:
                return None, "Hai trạm chuyển tuyến bị ngăn cách bởi đường lớn hoặc sông rạch, quãng đi bộ vòng quá xa."
            legs.append(w_leg)
        metro = line.code == "M1"
        ride = line.elapsed[b] - line.elapsed[a]
        leg_fare = _leg_fare(line, first, last, payment_method)
        legs.append(
            dict(
                mode="metro" if metro else "bus",
                route_code=line.code,
                route_id=line.route_id,
                outbound=line.outbound,
                stop_elapsed_minutes=round(float(line.elapsed[a]), 2),
                end_elapsed_minutes=round(float(line.elapsed[b]), 2),
                bus_ref=None if metro else line.code.split("_")[0],
                direction=line.direction,
                stop_codes=ids,
                stop_names=[names[s] for s in ids],
                from_stop_code=first,
                to_stop_code=last,
                from_stop_name=names[first],
                to_stop_name=names[last],
                coordinates=[points[s] for s in ids],
                shape=segment_shape(line, a, b, points),
                planned_minutes=ride + line.wait,
                travel_minutes=ride,
                wait_minutes=line.wait,
                planned_fare_vnd=leg_fare,
                is_transfer=i > 0,
            )
        )
        prev = names[last], last, points[last]

    tail = next(s["minutes"] for s in goal if s["code"] == prev[1])
    legs.append(walk_leg(prev, (destination[0][:110], "B", destination[1]), tail, online))
    if any(l["mode"] == "walk" and not l["approximate"] and l["meters"] > 2000 for l in legs):
        return None, "Quãng đi bộ thực tế vượt 2 km. Hãy thử một trạm khác."

    # Đồng bộ thời gian chờ thực tế từ departures.csv cho từng chặng (cả chiều xuôi lẫn chiều ngược)
    if not backwards:
        cursor = moment
        for leg in legs:
            if leg["mode"] != "walk" and has_timetable(leg.get("route_id"), leg.get("outbound")):
                sched_board, sched_wait, _ = next_departure_for_stop(
                    leg["route_id"], leg["outbound"], leg["stop_elapsed_minutes"], cursor
                )
                if sched_board is None or sched_wait is None:
                    break
                leg["wait_minutes"] = sched_wait
                leg["planned_minutes"] = leg["travel_minutes"] + sched_wait
            cursor += timedelta(minutes=leg["planned_minutes"])
    else:
        deadline = moment
        for leg in reversed(legs):
            if leg["mode"] != "walk" and has_timetable(leg.get("route_id"), leg.get("outbound")):
                board_dt, _, early_margin = latest_departure_for_stop(
                    leg["route_id"],
                    leg["outbound"],
                    leg["stop_elapsed_minutes"],
                    leg["end_elapsed_minutes"],
                    deadline,
                )
                if board_dt is None or early_margin is None:
                    return None, f"Buýt {leg.get('bus_ref') or leg['route_code']} không có chuyến kịp đến trước {moment:%H:%M}."
                span_min = (deadline - board_dt).total_seconds() / 60.0
                leg["wait_minutes"] = round(max(0.0, span_min - leg["travel_minutes"]), 2)
                leg["planned_minutes"] = span_min
            deadline -= timedelta(minutes=leg["planned_minutes"])

    for i, leg in enumerate(legs, 1):
        leg["leg_order"] = i
    minutes = sum(l["planned_minutes"] for l in legs)
    departure = moment - timedelta(minutes=minutes) if backwards else moment
    issue = check_legs(legs, departure)
    if issue:
        return None, issue

    walk_meters = sum(int(l.get("meters", 0)) for l in legs if l["mode"] == "walk")
    fares_list = [l["planned_fare_vnd"] for l in legs if l["mode"] != "walk"]
    total_fare = sum(fares_list) if fares_list and all(f is not None for f in fares_list) else None
    path = [legs[0]["from_stop_code"]] + [c for l in legs for c in l["stop_codes"][1:]]
    signature = hashlib.sha256(repr((origin, destination, sections)).encode()).hexdigest()
    return (
        dict(
            legs=legs,
            minutes=round(minutes, 2),
            transfers=len(sections) - 1,
            walk_meters=walk_meters,
            path=path,
            criteria=["time"],
            labels=[CITY_CRITERION_LABELS["time"]],
            merged_label=CITY_CRITERION_LABELS["time"],
            route_signature="city:" + signature,
            primary_route_code=lines[sections[0][0]].code,
            fare_vnd=total_fare,
            departure=departure,
            is_direct_walk=False,
        ),
        None,
    )


def plan_options(
    origin,
    destination,
    start,
    goal,
    moment,
    backwards: bool = False,
    online: bool = True,
    payment_method: str = "cashless",
    on_first_route: Callable[[dict], None] | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """
    Tìm nhiều phương án so sánh (Nhanh nhất / Tiết kiệm nhất / Ít chuyển tuyến / Ít đi bộ nhất)
    và tự động hỗ trợ đi bộ trực tiếp cả ban đêm (<= 2 km) khi phương tiện công cộng tạm nghỉ.
    """
    straight_m = distance(origin[1], destination[1])

    # Hai điểm rất gần nhau (<= 450 m, vd 33 m): luôn ưu tiên đi bộ trực tiếp, không đề xuất đi Metro/Buýt vòng vèo
    direct_walk = None
    if straight_m <= 2000:
        direct_walk = _build_direct_walk_option(origin, destination, moment, backwards, online)
        if direct_walk["walk_meters"] <= 450:
            return [direct_walk], None

    merged_by_key: dict[tuple, dict[str, Any]] = {}
    ordered_keys: list[tuple] = []
    last_error: str | None = None

    if start and goal:
        starts = tuple((s["code"], s["minutes"]) for s in start)
        ends = tuple((s["code"], s["minutes"]) for s in goal)
        for criterion in ("time", "fare", "transfers", "walk"):
            sections = list(_cached_sections(starts, ends, moment, backwards, criterion, payment_method))
            if not sections:
                continue
            key = tuple(sections)
            if key in merged_by_key:
                opt = merged_by_key[key]
                if criterion not in opt["criteria"]:
                    opt["criteria"].append(criterion)
                    opt["labels"].append(CITY_CRITERION_LABELS[criterion])
                    opt["merged_label"] = " · ".join(opt["labels"])
                continue
            opt, err = _materialize_sections(
                origin, destination, start, goal, sections, moment, backwards, online, payment_method
            )
            if err or opt is None:
                last_error = err or last_error
                continue
            opt["criteria"] = [criterion]
            opt["labels"] = [CITY_CRITERION_LABELS[criterion]]
            opt["merged_label"] = CITY_CRITERION_LABELS[criterion]
            merged_by_key[key] = opt
            ordered_keys.append(key)
            if len(ordered_keys) == 1 and on_first_route is not None:
                on_first_route(opt)

    options = [merged_by_key[k] for k in ordered_keys]

    # So sánh thời gian đi bộ trực tiếp với phương tiện công cộng (và cho phép đi bộ ban đêm <= 2 km khi hết xe)
    if direct_walk is not None:
        if not options:
            if direct_walk["walk_meters"] <= 2000:
                direct_walk["merged_label"] = "🚶 Đi bộ thẳng (0 đ · Hoạt động 24/7)"
                return [direct_walk], None
        else:
            fastest_transit_min = min(o["minutes"] for o in options)
            if direct_walk["minutes"] <= fastest_transit_min or (
                direct_walk["walk_meters"] <= 700 and direct_walk["minutes"] <= fastest_transit_min + 2.0
            ):
                options.insert(0, direct_walk)
            elif direct_walk["walk_meters"] <= 1200 and direct_walk["minutes"] <= 16.0:
                direct_walk["criteria"] = ["fare"]
                direct_walk["labels"] = ["🚶 Đi bộ thẳng (0 đ)"]
                direct_walk["merged_label"] = "🚶 Đi bộ thẳng (0 đ)"
                options.append(direct_walk)

    if not options:
        hint = next_opening_hint(origin[1], moment)
        base_msg = last_error or "Chưa tìm được tuyến phù hợp trong khung giờ này. Thử đổi giờ hoặc chọn trạm khác."
        if hint and "mở lại" not in base_msg and "Chuyến đầu" not in base_msg and "có chuyến lúc" not in base_msg:
            base_msg = f"{base_msg} Gợi ý: {hint}."
        return [], base_msg

    return options, None


def plan(origin, destination, start, goal, moment, backwards=False, online=True, payment_method="cashless"):
    """Giữ giao diện tương thích ngược: trả về phương án tốt nhất đầu tiên (option, error)."""
    options, error = plan_options(
        origin, destination, start, goal, moment, backwards=backwards, online=online, payment_method=payment_method
    )
    if error or not options:
        return None, error
    return options[0], None
