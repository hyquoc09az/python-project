"""M04: Tìm đường đa tiêu chí (UCS/A*) từ dữ liệu PostgreSQL và so sánh phương án."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, select

from src.db import fares, route_edges, route_stops, routes, stops
from src.routing import find_route

CRITERION_LABELS: dict[str, str] = {
    "time": "Nhanh nhất",
    "fare": "Rẻ nhất",
    "transfers": "Ít chuyển tuyến",
}

MODE_LABELS: dict[str, str] = {
    "walk": "Đi bộ",
    "bus": "Xe buýt",
    "metro": "Metro",
}


def list_routable_stops(engine: Engine) -> list[dict[str, Any]]:
    """Lấy danh sách các trạm/ga đủ điều kiện tìm đường để hiển thị trên giao diện."""
    with engine.connect() as conn:
        rows = conn.execute(
            select(stops)
            .where(stops.c.is_routable.is_(True))
            .order_by(stops.c.mode.desc(), stops.c.station_sequence, stops.c.stop_code)
        ).mappings().all()
    return [dict(r) for r in rows]


def lookup_network_routes(engine: Engine) -> list[dict[str, Any]]:
    """Lấy danh sách toàn bộ tuyến (cả định tuyến và chỉ tra cứu)."""
    with engine.connect() as conn:
        rows = conn.execute(
            select(routes).order_by(routes.c.mode.desc(), routes.c.is_routable.desc(), routes.c.route_code)
        ).mappings().all()
    return [dict(r) for r in rows]


def lookup_route_stop_sequence(
    engine: Engine,
    route_code: str | None = None,
    direction: str | None = None,
    keyword: str | None = None,
) -> list[dict[str, Any]]:
    """Tra cứu bảng thứ tự trạm (bao gồm đầy đủ 178 dòng buýt và 14 ga Metro)."""
    stmt = select(route_stops)
    if route_code:
        stmt = stmt.where(route_stops.c.route_code == route_code)
    if direction:
        stmt = stmt.where(route_stops.c.direction == direction)
    stmt = stmt.order_by(route_stops.c.route_code, route_stops.c.direction, route_stops.c.sequence)

    with engine.connect() as conn:
        rows = [dict(r) for r in conn.execute(stmt).mappings().all()]

    if keyword:
        kw = keyword.strip().casefold()
        rows = [
            r
            for r in rows
            if kw in r["stop_name"].casefold()
            or kw in r["route_code"].casefold()
            or kw in r["stop_occurrence_id"].casefold()
        ]
    return rows


def load_graph_from_db(engine: Engine, payment_method: str = "cashless") -> dict[str, Any]:
    """Chuyển dữ liệu mạng lưới trong PostgreSQL/SQLAlchemy thành đầu vào cho src/routing.py."""
    if payment_method not in ("cash", "cashless"):
        raise ValueError("Hình thức thanh toán phải là 'cash' hoặc 'cashless'")

    with engine.connect() as conn:
        stop_rows = conn.execute(
            select(stops).where(stops.c.is_routable.is_(True))
        ).mappings().all()
        route_rows = conn.execute(
            select(routes).where(routes.c.is_routable.is_(True))
        ).mappings().all()
        edge_rows = conn.execute(select(route_edges)).mappings().all()
        fare_rows = conn.execute(
            select(fares).where(fares.c.payment_method == payment_method)
        ).mappings().all()

    nodes: list[dict[str, Any]] = []
    stop_map: dict[str, dict[str, Any]] = {}
    for s in stop_rows:
        item = {
            "id": s["stop_code"],
            "name": s["stop_name"],
            "lat": s["lat"],
            "lon": s["lon"],
            "mode": s["mode"],
            "sequence": s["station_sequence"],
        }
        nodes.append(item)
        stop_map[s["stop_code"]] = item

    waits: dict[str, float] = {}
    route_map: dict[str, dict[str, Any]] = {}
    for r in route_rows:
        route_map[r["route_code"]] = dict(r)
        if r["wait_min"] is not None:
            waits[r["route_code"]] = float(r["wait_min"])

    edges: list[dict[str, Any]] = []
    for e in edge_rows:
        edge_dict: dict[str, Any] = {
            "from": e["from_stop_code"],
            "to": e["to_stop_code"],
            "mode": e["mode"],
            "minutes": float(e["minutes"]),
        }
        if e["route_code"]:
            edge_dict["route_id"] = e["route_code"]
        if e["bus_ref"]:
            edge_dict["bus_ref"] = e["bus_ref"]
        if e["distance_m"] is not None:
            edge_dict["distance_m_straight"] = float(e["distance_m"])
        edges.append(edge_dict)

    fares_dict: dict[str, dict[str, Any]] = {}
    for f in fare_rows:
        rcode = f["route_code"]
        if f["fare_type"] == "flat":
            fares_dict[rcode] = {
                "type": "flat",
                "amount": int(f["amount_vnd"]),
                "source": f["source_note"],
                "payment": f["payment_method"],
            }
        else:
            rule = fares_dict.setdefault(
                rcode,
                {
                    "type": "od",
                    "source": f["source_note"],
                    "payment": f["payment_method"],
                    "prices": {},
                },
            )
            origin = f["origin_stop_code"]
            dest = f["dest_stop_code"]
            if origin and dest:
                rule["prices"].setdefault(origin, {})[dest] = int(f["amount_vnd"])

    return {
        "nodes": nodes,
        "edges": edges,
        "waits": waits,
        "fares": fares_dict,
        "stop_map": stop_map,
        "route_map": route_map,
        "payment_method": payment_method,
    }


def _coord_of(stop_map: dict[str, dict[str, Any]], code: str) -> tuple[float, float] | None:
    s = stop_map.get(code)
    if s and s.get("lat") is not None and s.get("lon") is not None:
        return (float(s["lat"]), float(s["lon"]))
    return None


def build_legs_from_steps(
    steps: list[dict[str, Any]],
    stop_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Gom các bước cạnh nhỏ của routing.py thành danh sách chặng rõ ràng cho giao diện và lưu DB."""
    legs: list[dict[str, Any]] = []
    current_leg: dict[str, Any] | None = None

    for step in steps:
        action = step.get("action")
        if action == "alight":
            if current_leg is not None:
                current_leg["planned_fare_vnd"] = step.get("fare")
                legs.append(current_leg)
                current_leg = None
            continue

        mode = step["mode"]
        u = step["from"]
        v = step["to"]
        rcode = step.get("route_id") if mode != "walk" else None
        travel_min = float(step.get("minutes", 0.0))
        wait_min = float(step.get("wait", 0.0))
        is_transfer = bool(step.get("transfer", 0))

        if mode == "walk":
            if current_leg is not None:
                legs.append(current_leg)
                current_leg = None
            coords = [c for c in (_coord_of(stop_map, u), _coord_of(stop_map, v)) if c is not None]
            legs.append(
                {
                    "leg_order": len(legs) + 1,
                    "mode": "walk",
                    "mode_label": MODE_LABELS["walk"],
                    "route_code": None,
                    "from_stop_code": u,
                    "from_stop_name": stop_map.get(u, {}).get("name", u),
                    "to_stop_code": v,
                    "to_stop_name": stop_map.get(v, {}).get("name", v),
                    "stop_codes": [u, v],
                    "stop_names": [
                        stop_map.get(u, {}).get("name", u),
                        stop_map.get(v, {}).get("name", v),
                    ],
                    "coordinates": coords,
                    "travel_minutes": round(travel_min, 2),
                    "wait_minutes": 0.0,
                    "planned_minutes": round(travel_min, 2),
                    "planned_fare_vnd": 0,
                    "is_transfer": False,
                    "stops_count": 1,
                }
            )
            continue

        if action == "board" or current_leg is None or current_leg["route_code"] != rcode:
            if current_leg is not None:
                legs.append(current_leg)
            coords = [c for c in (_coord_of(stop_map, u), _coord_of(stop_map, v)) if c is not None]
            current_leg = {
                "leg_order": len(legs) + 1,
                "mode": mode,
                "mode_label": MODE_LABELS.get(mode, mode),
                "route_code": rcode,
                "bus_ref": step.get("bus_ref"),
                "from_stop_code": u,
                "from_stop_name": stop_map.get(u, {}).get("name", u),
                "to_stop_code": v,
                "to_stop_name": stop_map.get(v, {}).get("name", v),
                "stop_codes": [u, v],
                "stop_names": [
                    stop_map.get(u, {}).get("name", u),
                    stop_map.get(v, {}).get("name", v),
                ],
                "coordinates": coords,
                "travel_minutes": round(travel_min, 2),
                "wait_minutes": round(wait_min, 2),
                "planned_minutes": round(travel_min + wait_min, 2),
                "planned_fare_vnd": None,
                "is_transfer": is_transfer,
                "stops_count": 1,
            }
        else:
            current_leg["to_stop_code"] = v
            current_leg["to_stop_name"] = stop_map.get(v, {}).get("name", v)
            current_leg["stop_codes"].append(v)
            current_leg["stop_names"].append(stop_map.get(v, {}).get("name", v))
            c = _coord_of(stop_map, v)
            if c is not None:
                current_leg["coordinates"].append(c)
            current_leg["travel_minutes"] = round(current_leg["travel_minutes"] + travel_min, 2)
            current_leg["planned_minutes"] = round(
                current_leg["travel_minutes"] + current_leg["wait_minutes"], 2
            )
            current_leg["stops_count"] += 1

    if current_leg is not None:
        legs.append(current_leg)

    for idx, leg in enumerate(legs, start=1):
        leg["leg_order"] = idx
    return legs


def make_route_signature(start_stop: str, goal_stop: str, legs: list[dict[str, Any]]) -> str:
    """Tạo chữ ký định danh hành trình để nhóm các chuyến tương tự cho M09."""
    leg_tokens = [leg["route_code"] or leg["mode"] for leg in legs]
    return f"{start_stop}->{goal_stop}|{'-'.join(leg_tokens)}"


def compare_route_options(
    engine: Engine,
    start_stop: str,
    goal_stop: str,
    payment_method: str = "cashless",
    use_astar_for_time: bool = True,
    delay_model: Any = None,
    period: str = "morning_peak",
    weather: str = "rain",
    transfer_penalty: float = 0.0,
) -> dict[str, Any]:
    """
    Tìm phương án tốt nhất cho 3 tiêu chí (time, fare, transfers), gộp nhãn nếu trùng kết quả.
    Báo rõ nếu thiếu bảng vé hoặc không có đường nối.
    """
    graph_data = load_graph_from_db(engine, payment_method=payment_method)
    stop_map = graph_data["stop_map"]

    if start_stop not in stop_map or goal_stop not in stop_map:
        return {
            "start_stop": start_stop,
            "goal_stop": goal_stop,
            "payment_method": payment_method,
            "options": [],
            "warnings": [],
            "error": "Điểm đi hoặc điểm đến không có trong mạng lưới tìm đường.",
            "stop_map": stop_map,
            "delay_simulated": bool(delay_model is not None),
        }

    if start_stop == goal_stop:
        stop_info = stop_map[start_stop]
        return {
            "start_stop": start_stop,
            "goal_stop": goal_stop,
            "payment_method": payment_method,
            "options": [
                {
                    "criteria": ["time", "fare", "transfers"],
                    "labels": [CRITERION_LABELS["time"], CRITERION_LABELS["fare"], CRITERION_LABELS["transfers"]],
                    "merged_label": "Nhanh nhất · Rẻ nhất · Ít chuyển tuyến",
                    "algorithm": "ucs",
                    "minutes": 0.0,
                    "fare_vnd": 0,
                    "transfers": 0,
                    "path": [start_stop],
                    "stop_names": [stop_info["name"]],
                    "legs": [],
                    "route_signature": f"{start_stop}->{goal_stop}|SAME",
                    "primary_route_code": None,
                }
            ],
            "warnings": ["Điểm đi và điểm đến trùng nhau."],
            "error": None,
            "stop_map": stop_map,
            "delay_simulated": False,
        }

    warnings: list[str] = []
    merged_by_key: dict[tuple[Any, ...], dict[str, Any]] = {}
    ordered_keys: list[tuple[Any, ...]] = []
    no_path_error: str | None = None

    for criterion in ("time", "fare", "transfers"):
        algorithm = "astar" if (criterion == "time" and use_astar_for_time) else "ucs"
        try:
            res = find_route(
                edges=graph_data["edges"],
                start=start_stop,
                goal=goal_stop,
                algorithm=algorithm,
                criterion=criterion,
                nodes=graph_data["nodes"],
                fares=graph_data["fares"],
                waits=graph_data["waits"],
                transfer_penalty=transfer_penalty,
                delay_model=delay_model,
                period=period,
                weather=weather,
            )
        except ValueError as exc:
            msg = str(exc)
            if "heuristic" in msg.lower() and algorithm == "astar":
                # Fallback sang UCS nếu tọa độ/vận tốc không thỏa heuristic
                algorithm = "ucs"
                try:
                    res = find_route(
                        edges=graph_data["edges"],
                        start=start_stop,
                        goal=goal_stop,
                        algorithm="ucs",
                        criterion=criterion,
                        nodes=graph_data["nodes"],
                        fares=graph_data["fares"],
                        waits=graph_data["waits"],
                        transfer_penalty=transfer_penalty,
                        delay_model=delay_model,
                        period=period,
                        weather=weather,
                    )
                    warnings.append(f"Tiêu chí {CRITERION_LABELS[criterion]} chuyển sang UCS do: {msg}")
                except ValueError as exc2:
                    msg = str(exc2)
                    if "Không có đường" in msg:
                        no_path_error = msg
                    else:
                        warnings.append(f"Tiêu chí {CRITERION_LABELS[criterion]}: {msg}")
                    continue
            elif "bảng vé" in msg.lower():
                warnings.append(f"Không thể tối ưu theo tiêu chí {CRITERION_LABELS[criterion]}: {msg}")
                continue
            elif "Không có đường" in msg:
                no_path_error = f"Không có đường nối từ {stop_map[start_stop]['name']} đến {stop_map[goal_stop]['name']}."
                continue
            else:
                warnings.append(f"Tiêu chí {CRITERION_LABELS[criterion]}: {msg}")
                continue

        legs = build_legs_from_steps(res["steps"], stop_map)
        route_sig = make_route_signature(start_stop, goal_stop, legs)
        dedup_key = (
            tuple(res["path"]),
            tuple((leg["mode"], leg["route_code"]) for leg in legs),
        )

        if dedup_key in merged_by_key:
            opt = merged_by_key[dedup_key]
            if criterion not in opt["criteria"]:
                opt["criteria"].append(criterion)
                opt["labels"].append(CRITERION_LABELS[criterion])
                opt["merged_label"] = " · ".join(opt["labels"])
        else:
            transit_routes = [leg["route_code"] for leg in legs if leg["route_code"]]
            opt = {
                "criteria": [criterion],
                "labels": [CRITERION_LABELS[criterion]],
                "merged_label": CRITERION_LABELS[criterion],
                "algorithm": algorithm,
                "minutes": round(float(res["minutes"]), 2),
                "fare_vnd": int(res["fare"]) if res["fare"] is not None else None,
                "transfers": int(res["transfers"]),
                "path": list(res["path"]),
                "stop_names": [stop_map.get(code, {}).get("name", code) for code in res["path"]],
                "legs": legs,
                "route_signature": route_sig,
                "primary_route_code": transit_routes[0] if transit_routes else None,
                "transit_routes": transit_routes,
                "expanded": res["expanded"],
                "heuristic": res["heuristic"],
            }
            merged_by_key[dedup_key] = opt
            ordered_keys.append(dedup_key)

    options = [merged_by_key[k] for k in ordered_keys]
    if not options and not no_path_error:
        no_path_error = f"Không tìm được phương án phù hợp từ {stop_map[start_stop]['name']} đến {stop_map[goal_stop]['name']}."

    return {
        "start_stop": start_stop,
        "start_name": stop_map[start_stop]["name"],
        "goal_stop": goal_stop,
        "goal_name": stop_map[goal_stop]["name"],
        "payment_method": payment_method,
        "options": options,
        "warnings": warnings,
        "error": no_path_error if not options else None,
        "stop_map": stop_map,
        "delay_simulated": bool(delay_model is not None),
        "delay_context": {"period": period, "weather": weather} if delay_model is not None else None,
    }
