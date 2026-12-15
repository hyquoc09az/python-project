"""M07: Lưu hành trình quen thuộc, quản lý chuyến đi, các chặng và chuyển trạng thái an toàn."""

from __future__ import annotations

from datetime import date, datetime, timedelta
import json
from typing import Any

from sqlalchemy import Engine, and_, asc, delete, desc, func, select, update

from src.db import now_vn, saved_routes, stops, to_vn_tz, trip_legs, trips

_UNSET = object()

STATUS_LABELS: dict[str, str] = {
    "planned": "Dự kiến",
    "in_progress": "Đang đi",
    "completed": "Đã đến",
}


def is_planned_trip_overdue(
    trip: dict[str, Any],
    reference_dt: datetime | None = None,
    grace_minutes: int = 30,
) -> bool:
    """Kiểm tra chuyến dự kiến đã quá giờ dự kiến hay chưa (mặc định trễ quá 30 phút)."""
    if trip.get("status") != "planned":
        return False
    sched = to_vn_tz(trip.get("target_arrival_at") or trip.get("recommended_departure_at"))
    if sched is None:
        return False
    ref = to_vn_tz(reference_dt) or now_vn()
    return (sched + timedelta(minutes=grace_minutes)) < ref


def split_planned_trips(
    planned_trips: list[dict[str, Any]],
    reference_dt: datetime | None = None,
    grace_minutes: int = 30,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Tách danh sách chuyến dự kiến thành (sắp tới còn hạn, đã quá hạn)."""
    upcoming: list[dict[str, Any]] = []
    overdue: list[dict[str, Any]] = []
    for t in planned_trips:
        if is_planned_trip_overdue(t, reference_dt=reference_dt, grace_minutes=grace_minutes):
            overdue.append(t)
        else:
            upcoming.append(t)
    return upcoming, overdue


def format_fare_display(fare_vnd: int | None) -> str:
    """Phân biệt rõ vé 0 đồng (hợp lệ) với chuyến chưa ghi nhận tiền."""
    if fare_vnd is None:
        return "Chưa ghi tiền"
    if int(fare_vnd) == 0:
        return "0 đ (Miễn phí / 0 đồng)"
    return f"{int(fare_vnd):,} đ".replace(",", ".")


# --- Hành trình quen thuộc (saved_routes) ---


def parse_saved_route_addr_meta(notes: str | None) -> dict[str, Any] | None:
    """Giải mã thông tin địa chỉ lưu kèm trong saved_routes.notes (tiền tố ADDR:)."""
    if not notes or not str(notes).startswith("ADDR:"):
        return None
    try:
        data = json.loads(str(notes)[5:])
        if isinstance(data, dict) and data.get("start") and data.get("end"):
            return data
    except (TypeError, ValueError):
        return None
    return None


def _same_saved_address_meta(a: dict[str, Any] | None, b: dict[str, Any] | None) -> bool:
    if not a or not b:
        return False
    try:
        if (
            round(float(a["start_lat"]), 4) == round(float(b["start_lat"]), 4)
            and round(float(a["start_lon"]), 4) == round(float(b["start_lon"]), 4)
            and round(float(a["end_lat"]), 4) == round(float(b["end_lat"]), 4)
            and round(float(a["end_lon"]), 4) == round(float(b["end_lon"]), 4)
        ):
            return True
    except (KeyError, TypeError, ValueError):
        pass
    return (
        str(a.get("start", "")).strip().casefold() == str(b.get("start", "")).strip().casefold()
        and str(a.get("end", "")).strip().casefold() == str(b.get("end", "")).strip().casefold()
    )


def save_favorite_route(
    engine: Engine,
    user_id: int,
    label: str,
    origin_stop_code: str,
    dest_stop_code: str,
    preferred_criterion: str = "time",
    payment_method: str = "cashless",
    default_arrival_time: str | None = None,
    route_signature: str | None = None,
    notes: str | None = None,
    deduplicate: bool = False,
) -> dict[str, Any]:
    """Lưu hoặc cập nhật hành trình quen thuộc (vd: Nhà → Trường) của người dùng."""
    clean_label = label.strip()
    if not clean_label:
        raise ValueError("Tên hành trình quen thuộc không được để trống.")
    safe_criterion = preferred_criterion if preferred_criterion in ("time", "fare", "transfers") else "time"
    now = now_vn()
    new_addr_meta = parse_saved_route_addr_meta(notes)

    already_existed = False
    sr_id: int | None = None

    with engine.begin() as conn:
        existing = conn.execute(
            select(saved_routes).where(
                and_(saved_routes.c.user_id == user_id, saved_routes.c.label == clean_label)
            )
        ).mappings().first()

        if existing is not None:
            if deduplicate:
                sr_id = int(existing["id"])
                already_existed = True
            else:
                conn.execute(
                    update(saved_routes)
                    .where(saved_routes.c.id == existing["id"])
                    .values(
                        origin_stop_code=origin_stop_code,
                        dest_stop_code=dest_stop_code,
                        preferred_criterion=safe_criterion,
                        payment_method=payment_method,
                        default_arrival_time=default_arrival_time,
                        route_signature=route_signature,
                        notes=notes,
                        updated_at=now,
                    )
                )
                sr_id = int(existing["id"])
        elif deduplicate:
            user_rows = conn.execute(
                select(saved_routes).where(saved_routes.c.user_id == user_id)
            ).mappings().all()
            for cand in user_rows:
                cand_addr = parse_saved_route_addr_meta(cand.get("notes"))
                if new_addr_meta is not None:
                    if _same_saved_address_meta(new_addr_meta, cand_addr):
                        sr_id = int(cand["id"])
                        already_existed = True
                        break
                elif cand_addr is None and (
                    cand["origin_stop_code"] == origin_stop_code
                    and cand["dest_stop_code"] == dest_stop_code
                    and (not route_signature or cand.get("route_signature") == route_signature)
                ):
                    sr_id = int(cand["id"])
                    already_existed = True
                    break

        if sr_id is None:
            res = conn.execute(
                saved_routes.insert().values(
                    user_id=user_id,
                    label=clean_label,
                    origin_stop_code=origin_stop_code,
                    dest_stop_code=dest_stop_code,
                    preferred_criterion=safe_criterion,
                    payment_method=payment_method,
                    default_arrival_time=default_arrival_time,
                    route_signature=route_signature,
                    notes=notes,
                    created_at=now,
                    updated_at=now,
                )
            )
            sr_id = int(res.inserted_primary_key[0])

    result = get_saved_route(engine, user_id, sr_id)
    assert result is not None
    result["already_existed"] = already_existed
    return result


def get_saved_route(engine: Engine, user_id: int, saved_route_id: int) -> dict[str, Any] | None:
    with engine.connect() as conn:
        row = conn.execute(
            select(saved_routes).where(
                and_(saved_routes.c.id == saved_route_id, saved_routes.c.user_id == user_id)
            )
        ).mappings().first()
        if not row:
            return None
        stop_rows = conn.execute(
            select(stops.c.stop_code, stops.c.stop_name).where(
                stops.c.stop_code.in_([row["origin_stop_code"], row["dest_stop_code"]])
            )
        ).all()
        name_map = {code: name for code, name in stop_rows}
    item = dict(row)
    item["origin_name"] = name_map.get(item["origin_stop_code"], item["origin_stop_code"])
    item["dest_name"] = name_map.get(item["dest_stop_code"], item["dest_stop_code"])
    return item


def list_saved_routes(engine: Engine, user_id: int) -> list[dict[str, Any]]:
    """Danh sách hành trình quen thuộc của riêng user_id."""
    with engine.connect() as conn:
        rows = conn.execute(
            select(saved_routes)
            .where(saved_routes.c.user_id == user_id)
            .order_by(desc(saved_routes.c.updated_at), saved_routes.c.label)
        ).mappings().all()
        stop_rows = conn.execute(select(stops.c.stop_code, stops.c.stop_name)).all()
        name_map = {code: name for code, name in stop_rows}

    result = []
    for r in rows:
        item = dict(r)
        item["origin_name"] = name_map.get(item["origin_stop_code"], item["origin_stop_code"])
        item["dest_name"] = name_map.get(item["dest_stop_code"], item["dest_stop_code"])
        result.append(item)
    return result


def delete_saved_route(engine: Engine, user_id: int, saved_route_id: int) -> bool:
    """Xóa hành trình quen thuộc (chặn xóa dữ liệu người khác)."""
    with engine.begin() as conn:
        row = conn.execute(
            select(saved_routes.c.user_id).where(saved_routes.c.id == saved_route_id)
        ).first()
        if row is None:
            return False
        if int(row[0]) != int(user_id):
            raise PermissionError("Bạn không có quyền xóa hành trình của người dùng khác.")
        conn.execute(delete(saved_routes).where(saved_routes.c.id == saved_route_id))
        return True


# --- Nhật ký chuyến đi (trips + trip_legs) ---


def _attach_legs(conn, trip_row: dict[str, Any]) -> dict[str, Any]:
    leg_rows = conn.execute(
        select(trip_legs)
        .where(trip_legs.c.trip_id == trip_row["id"])
        .order_by(trip_legs.c.leg_order)
    ).mappings().all()
    trip_row["legs"] = [dict(l) for l in leg_rows]
    trip_row["status_label"] = STATUS_LABELS.get(trip_row["status"], trip_row["status"])
    trip_row["actual_fare_display"] = format_fare_display(trip_row["actual_fare_vnd"])
    return trip_row


def _encode_leg_stop_code(code: Any, coords: Any, coord_index: int) -> str | None:
    """Giữ mã trạm thật; nếu là điểm tự do ('A'/'B'/None) và có tọa độ thì mã hóa GEO:lat,lon."""
    clean = str(code).strip() if code is not None else ""
    if clean and clean not in ("A", "B"):
        return clean
    if isinstance(coords, (list, tuple)) and coords:
        try:
            pt = coords[coord_index]
            if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                lat, lon = float(pt[0]), float(pt[1])
                if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
                    return f"GEO:{lat:.6f},{lon:.6f}"
        except (TypeError, ValueError, IndexError):
            pass
    return clean or None


def _insert_legs(conn, trip_id: int, legs: list[dict[str, Any]] | None) -> None:
    if not legs:
        return
    leg_payloads = []
    for idx, leg in enumerate(legs, start=1):
        mode = str(leg.get("mode", "bus")).lower()
        if mode not in ("walk", "bus", "metro"):
            mode = "bus"
        coords = leg.get("coordinates")
        from_code = _encode_leg_stop_code(leg.get("from_stop_code"), coords, 0)
        to_code = _encode_leg_stop_code(leg.get("to_stop_code"), coords, -1)
        leg_payloads.append(
            {
                "trip_id": trip_id,
                "leg_order": int(leg.get("leg_order", idx)),
                "mode": mode,
                "route_code": leg.get("route_code"),
                "from_stop_code": from_code,
                "from_stop_name": str(leg.get("from_stop_name") or leg.get("from_stop_code") or "Điểm đi"),
                "to_stop_code": to_code,
                "to_stop_name": str(leg.get("to_stop_name") or leg.get("to_stop_code") or "Điểm đến"),
                "planned_minutes": float(leg["planned_minutes"]) if leg.get("planned_minutes") is not None else None,
                "wait_minutes": float(leg["wait_minutes"]) if leg.get("wait_minutes") is not None else None,
                "planned_fare_vnd": int(leg["planned_fare_vnd"]) if leg.get("planned_fare_vnd") is not None else None,
                "actual_minutes": float(leg["actual_minutes"]) if leg.get("actual_minutes") is not None else None,
                "is_transfer": bool(leg.get("is_transfer", False)),
            }
        )
    conn.execute(trip_legs.insert(), leg_payloads)


def create_planned_trip(
    engine: Engine,
    user_id: int,
    option: dict[str, Any],
    origin_stop_code: str | None,
    origin_name: str,
    dest_stop_code: str | None,
    dest_name: str,
    route_label: str | None = None,
    travel_mode: str = "normal",
    day_type: str = "weekday",
    target_arrival_at: datetime | None = None,
    recommended_departure_at: datetime | None = None,
    saved_route_id: int | None = None,
    notes: str | None = None,
    data_source: str = "real",
    deduplicate: bool = False,
) -> dict[str, Any]:
    """Lưu chuyến dự kiến từ kết quả tìm đường M04 kèm đầy đủ các chặng."""
    now = now_vn()
    label = (route_label or f"{origin_name} → {dest_name}").strip()
    criterion = option["criteria"][0] if option.get("criteria") else "time"
    target_vn = to_vn_tz(target_arrival_at)
    route_sig = option.get("route_signature")

    with engine.begin() as conn:
        if deduplicate:
            candidates = conn.execute(
                select(trips)
                .where(
                    and_(
                        trips.c.user_id == user_id,
                        trips.c.status == "planned",
                        trips.c.origin_stop_code == origin_stop_code,
                        trips.c.dest_stop_code == dest_stop_code,
                        trips.c.route_signature == route_sig,
                        trips.c.travel_mode == travel_mode,
                    )
                )
                .order_by(desc(trips.c.id))
            ).mappings().all()
            for cand in candidates:
                if to_vn_tz(cand["target_arrival_at"]) == target_vn:
                    existing = _attach_legs(conn, dict(cand))
                    existing["already_existed"] = True
                    return existing

        res = conn.execute(
            trips.insert().values(
                user_id=user_id,
                saved_route_id=saved_route_id,
                route_label=label,
                origin_stop_code=origin_stop_code,
                origin_name=origin_name,
                dest_stop_code=dest_stop_code,
                dest_name=dest_name,
                route_signature=route_sig,
                primary_route_code=option.get("primary_route_code"),
                criterion=criterion,
                status="planned",
                travel_mode=travel_mode,
                day_type=day_type,
                target_arrival_at=target_vn,
                recommended_departure_at=to_vn_tz(recommended_departure_at),
                planned_minutes=float(option["minutes"]) if option.get("minutes") is not None else None,
                planned_fare_vnd=int(option["fare_vnd"]) if option.get("fare_vnd") is not None else None,
                planned_transfers=int(option["transfers"]) if option.get("transfers") is not None else None,
                started_at=None,
                ended_at=None,
                actual_minutes=None,
                wait_minutes=None,
                actual_fare_vnd=None,  # Chưa ghi tiền thực trả
                notes=notes,
                data_source=data_source,
                created_at=now,
                updated_at=now,
            )
        )
        trip_id = int(res.inserted_primary_key[0])
        _insert_legs(conn, trip_id, option.get("legs", []))
        row = dict(conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().one())
        attached = _attach_legs(conn, row)
        attached["already_existed"] = False
        return attached


def create_manual_trip(
    engine: Engine,
    user_id: int,
    route_label: str,
    origin_name: str,
    dest_name: str,
    primary_route_code: str | None = None,
    origin_stop_code: str | None = None,
    dest_stop_code: str | None = None,
    route_signature: str | None = None,
    status: str = "completed",
    travel_mode: str = "normal",
    day_type: str = "weekday",
    target_arrival_at: datetime | None = None,
    recommended_departure_at: datetime | None = None,
    started_at: datetime | None = None,
    ended_at: datetime | None = None,
    planned_minutes: float | None = None,
    planned_fare_vnd: int | None = None,
    planned_transfers: int | None = None,
    actual_minutes: float | None = None,
    wait_minutes: float | None = None,
    actual_fare_vnd: int | None = None,
    notes: str | None = None,
    legs: list[dict[str, Any]] | None = None,
    data_source: str = "real",
) -> dict[str, Any]:
    """Thêm chuyến thủ công (có thể lưu vé 0 đồng hoặc để trống chưa ghi tiền)."""
    if status not in ("planned", "in_progress", "completed"):
        raise ValueError("Trạng thái chuyến không hợp lệ.")
    if status == "planned":
        if actual_fare_vnd is not None:
            raise ValueError("Chuyến dự kiến chưa thực hiện không được ghi nhận tiền thực trả.")
        if actual_minutes is not None or wait_minutes is not None:
            raise ValueError("Chuyến dự kiến chưa thực hiện không được ghi nhận thời lượng hoặc phút chờ thực tế.")
    if actual_fare_vnd is not None and int(actual_fare_vnd) < 0:
        raise ValueError("Tiền vé thực trả không được âm.")
    if actual_minutes is not None and float(actual_minutes) < 0:
        raise ValueError("Thời lượng thực tế không được âm.")

    now = now_vn()
    s_at = to_vn_tz(started_at)
    e_at = to_vn_tz(ended_at)
    computed_actual = actual_minutes
    if computed_actual is None and s_at is not None and e_at is not None:
        computed_actual = round(max(0.0, (e_at - s_at).total_seconds() / 60.0), 2)

    if route_signature is None and origin_stop_code and dest_stop_code:
        token = primary_route_code or "MANUAL"
        route_signature = f"{origin_stop_code}->{dest_stop_code}|{token}"

    with engine.begin() as conn:
        res = conn.execute(
            trips.insert().values(
                user_id=user_id,
                saved_route_id=None,
                route_label=route_label.strip() or f"{origin_name} → {dest_name}",
                origin_stop_code=origin_stop_code,
                origin_name=origin_name.strip(),
                dest_stop_code=dest_stop_code,
                dest_name=dest_name.strip(),
                route_signature=route_signature,
                primary_route_code=primary_route_code,
                criterion="time",
                status=status,
                travel_mode=travel_mode,
                day_type=day_type,
                target_arrival_at=to_vn_tz(target_arrival_at),
                recommended_departure_at=to_vn_tz(recommended_departure_at),
                planned_minutes=float(planned_minutes) if planned_minutes is not None else None,
                planned_fare_vnd=int(planned_fare_vnd) if planned_fare_vnd is not None else None,
                planned_transfers=int(planned_transfers) if planned_transfers is not None else None,
                started_at=s_at,
                ended_at=e_at,
                actual_minutes=float(computed_actual) if computed_actual is not None else None,
                wait_minutes=float(wait_minutes) if wait_minutes is not None else None,
                actual_fare_vnd=int(actual_fare_vnd) if actual_fare_vnd is not None else None,
                notes=notes,
                data_source=data_source,
                created_at=now,
                updated_at=now,
            )
        )
        trip_id = int(res.inserted_primary_key[0])
        _insert_legs(conn, trip_id, legs)
        row = dict(conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().one())
        return _attach_legs(conn, row)


def get_trip(engine: Engine, user_id: int, trip_id: int) -> dict[str, Any] | None:
    """Đọc chi tiết chuyến (chỉ trả về nếu thuộc user_id)."""
    with engine.connect() as conn:
        row = conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().first()
        if row is None:
            return None
        if int(row["user_id"]) != int(user_id):
            raise PermissionError("Bạn không có quyền xem chuyến đi của người dùng khác.")
        return _attach_legs(conn, dict(row))


def get_active_trip(engine: Engine, user_id: int) -> dict[str, Any] | None:
    """Tìm chuyến đang đi gần nhất của user_id (giữ trạng thái khi mở lại web/đăng nhập lại)."""
    with engine.connect() as conn:
        row = conn.execute(
            select(trips)
            .where(and_(trips.c.user_id == user_id, trips.c.status == "in_progress"))
            .order_by(desc(trips.c.started_at), desc(trips.c.updated_at))
        ).mappings().first()
        if row is None:
            return None
        return _attach_legs(conn, dict(row))


def list_trips(
    engine: Engine,
    user_id: int,
    status: str | None = None,
    route_code: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    keyword: str | None = None,
    data_source: str | None = None,
    include_legs: bool = True,
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Lọc danh sách chuyến đi của riêng user_id theo trạng thái, tuyến, ngày và từ khóa (tránh N+1 SQL)."""
    conditions = [trips.c.user_id == user_id]
    if status and status != "all":
        conditions.append(trips.c.status == status)
    if data_source and data_source != "all":
        conditions.append(trips.c.data_source == data_source)

    if status == "planned":
        order_clauses = (
            asc(func.coalesce(trips.c.target_arrival_at, trips.c.recommended_departure_at, trips.c.created_at)),
            desc(trips.c.id),
        )
    else:
        order_clauses = (desc(trips.c.created_at), desc(trips.c.id))

    with engine.connect() as conn:
        rows = conn.execute(
            select(trips)
            .where(and_(*conditions))
            .order_by(*order_clauses)
        ).mappings().all()

        if not rows:
            return []

        # Batch-load toàn bộ trip_legs trong 1 truy vấn SQL duy nhất (khắc phục lỗi N+1)
        trip_ids = [int(r["id"]) for r in rows]
        legs_by_trip: dict[int, list[dict[str, Any]]] = {tid: [] for tid in trip_ids}
        if include_legs:
            leg_rows = conn.execute(
                select(trip_legs)
                .where(trip_legs.c.trip_id.in_(trip_ids))
                .order_by(trip_legs.c.trip_id, trip_legs.c.leg_order)
            ).mappings().all()
            for leg in leg_rows:
                legs_by_trip[int(leg["trip_id"])].append(dict(leg))
        elif route_code and route_code != "all":
            leg_rows = conn.execute(
                select(trip_legs.c.trip_id, trip_legs.c.route_code).where(
                    trip_legs.c.trip_id.in_(trip_ids)
                )
            ).all()
            for tid, rcode in leg_rows:
                if rcode:
                    legs_by_trip[int(tid)].append({"route_code": rcode})

        results: list[dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            tid = int(item["id"])
            item_legs = legs_by_trip.get(tid, [])
            item["status_label"] = STATUS_LABELS.get(item["status"], item["status"])
            item["is_overdue"] = is_planned_trip_overdue(item)
            item["actual_fare_display"] = format_fare_display(item["actual_fare_vnd"])

            # Lọc theo ngày (ưu tiên started_at -> target_arrival_at -> created_at)
            ref_dt = to_vn_tz(item["started_at"] or item["target_arrival_at"] or item["created_at"])
            ref_date = ref_dt.date() if ref_dt is not None else None
            if date_from and (ref_date is None or ref_date < date_from):
                continue
            if date_to and (ref_date is None or ref_date > date_to):
                continue

            # Lọc theo mã tuyến (trên primary_route_code hoặc trong các chặng)
            if route_code and route_code != "all":
                leg_codes = {l.get("route_code") for l in item_legs if l.get("route_code")}
                if item.get("primary_route_code") != route_code and route_code not in leg_codes:
                    continue

            if keyword:
                kw = keyword.strip().casefold()
                haystack = " ".join(
                    str(x or "")
                    for x in (
                        item.get("route_label"),
                        item.get("origin_name"),
                        item.get("dest_name"),
                        item.get("primary_route_code"),
                        item.get("notes"),
                    )
                ).casefold()
                if kw not in haystack:
                    continue

            item["legs"] = item_legs if include_legs else []
            results.append(item)
            if len(results) >= limit:
                break
    return results


def start_trip(
    engine: Engine,
    user_id: int,
    trip_id: int,
    started_at: datetime | None = None,
) -> tuple[dict[str, Any], bool]:
    """
    Chuyển trạng thái Dự kiến -> Đang đi và ghi dấu thời gian ngay vào DB.
    Xử lý bấm lặp: nếu đã 'in_progress' thì giữ nguyên mốc started_at, trả về (trip, False).
    """
    now = to_vn_tz(started_at) or now_vn()
    with engine.begin() as conn:
        row = conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().first()
        if row is None:
            raise ValueError("Không tìm thấy chuyến đi.")
        if int(row["user_id"]) != int(user_id):
            raise PermissionError("Bạn không có quyền bắt đầu chuyến đi của người dùng khác.")

        if row["status"] == "in_progress":
            return _attach_legs(conn, dict(row)), False
        if row["status"] == "completed":
            raise ValueError("Chuyến đi này đã hoàn tất, không thể bắt đầu lại.")

        other_active = conn.execute(
            select(trips.c.id, trips.c.route_label)
            .where(
                and_(
                    trips.c.user_id == user_id,
                    trips.c.status == "in_progress",
                    trips.c.id != trip_id,
                )
            )
            .order_by(desc(trips.c.started_at), desc(trips.c.id))
        ).mappings().first()
        if other_active is not None:
            raise ValueError(
                f"Bạn đang có chuyến #{other_active['id']} ({other_active['route_label']}) đang đi. "
                "Hãy bấm 'Đã đến nơi' cho chuyến đó trước khi bắt đầu chuyến mới."
            )

        conn.execute(
            update(trips)
            .where(trips.c.id == trip_id)
            .values(status="in_progress", started_at=now, updated_at=now_vn())
        )
        updated = dict(conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().one())
        return _attach_legs(conn, updated), True


def cancel_active_trip(
    engine: Engine,
    user_id: int,
    trip_id: int,
) -> dict[str, Any]:
    """Hủy chuyến đang đi (trả về trạng thái Dự kiến để tránh tạo bản ghi 0 phút làm sai thống kê)."""
    with engine.begin() as conn:
        row = conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().first()
        if row is None:
            raise ValueError("Không tìm thấy chuyến đi.")
        if int(row["user_id"]) != int(user_id):
            raise PermissionError("Bạn không có quyền thao tác chuyến đi của người dùng khác.")
        if row["status"] != "in_progress":
            raise ValueError("Chỉ có thể hủy chuyến đang ở trạng thái Đang đi.")

        conn.execute(
            update(trips)
            .where(trips.c.id == trip_id)
            .values(
                status="planned",
                started_at=None,
                ended_at=None,
                actual_minutes=None,
                wait_minutes=None,
                actual_fare_vnd=None,
                updated_at=now_vn(),
            )
        )
        updated = dict(conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().one())
        return _attach_legs(conn, updated)


def complete_trip(
    engine: Engine,
    user_id: int,
    trip_id: int,
    ended_at: datetime | None = None,
    actual_fare_vnd: Any = _UNSET,
    wait_minutes: Any = _UNSET,
    notes: Any = _UNSET,
) -> tuple[dict[str, Any], bool]:
    """
    Chuyển trạng thái Đang đi -> Đã đến, tính actual_minutes và lưu mốc kết thúc.
    Xử lý bấm lặp: bấm Đã đến nơi lần hai GIỮ NGUYÊN ended_at và actual_minutes, trả về (trip, False).
    """
    end_ts = to_vn_tz(ended_at) or now_vn()
    with engine.begin() as conn:
        row = conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().first()
        if row is None:
            raise ValueError("Không tìm thấy chuyến đi.")
        if int(row["user_id"]) != int(user_id):
            raise PermissionError("Bạn không có quyền hoàn tất chuyến đi của người dùng khác.")

        # Idempotent: bấm lần 2 giữ nguyên mốc kết thúc và thời lượng đã ghi nhận
        if row["status"] == "completed":
            return _attach_legs(conn, dict(row)), False

        start_ts = to_vn_tz(row["started_at"])
        if start_ts is None:
            start_ts = end_ts
            actual_min = float(row["planned_minutes"]) if row["planned_minutes"] is not None else 0.0
        else:
            actual_min = round(max(0.0, (end_ts - start_ts).total_seconds() / 60.0), 2)

        values: dict[str, Any] = {
            "status": "completed",
            "started_at": start_ts,
            "ended_at": end_ts,
            "actual_minutes": actual_min,
            "updated_at": now_vn(),
        }
        if actual_fare_vnd is not _UNSET:
            if actual_fare_vnd is not None and int(actual_fare_vnd) < 0:
                raise ValueError("Tiền thực trả không được âm.")
            values["actual_fare_vnd"] = int(actual_fare_vnd) if actual_fare_vnd is not None else None
        if wait_minutes is not _UNSET:
            if wait_minutes is not None and float(wait_minutes) < 0:
                raise ValueError("Số phút chờ không được âm.")
            values["wait_minutes"] = float(wait_minutes) if wait_minutes is not None else None
        if notes is not _UNSET:
            values["notes"] = notes

        conn.execute(update(trips).where(trips.c.id == trip_id).values(**values))
        updated = dict(conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().one())
        return _attach_legs(conn, updated), True


def update_trip(
    engine: Engine,
    user_id: int,
    trip_id: int,
    actual_fare_vnd: Any = _UNSET,
    wait_minutes: Any = _UNSET,
    actual_minutes: Any = _UNSET,
    notes: Any = _UNSET,
    route_label: Any = _UNSET,
    primary_route_code: Any = _UNSET,
) -> dict[str, Any]:
    """Sửa thông tin chuyến (bổ sung tiền thực trả, số phút chờ, ghi chú...) có kiểm tra quyền."""
    with engine.begin() as conn:
        row = conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().first()
        if row is None:
            raise ValueError("Không tìm thấy chuyến đi.")
        if int(row["user_id"]) != int(user_id):
            raise PermissionError("Bạn không có quyền sửa chuyến đi của người dùng khác.")

        values: dict[str, Any] = {"updated_at": now_vn()}
        if actual_fare_vnd is not _UNSET:
            if actual_fare_vnd is not None and row["status"] == "planned":
                raise ValueError("Chuyến dự kiến chưa thực hiện không được ghi nhận tiền thực trả.")
            if actual_fare_vnd is not None and int(actual_fare_vnd) < 0:
                raise ValueError("Tiền thực trả không được âm.")
            values["actual_fare_vnd"] = int(actual_fare_vnd) if actual_fare_vnd is not None else None
        if wait_minutes is not _UNSET:
            if wait_minutes is not None and row["status"] == "planned":
                raise ValueError("Chuyến dự kiến chưa thực hiện không được ghi nhận số phút chờ thực tế.")
            if wait_minutes is not None and float(wait_minutes) < 0:
                raise ValueError("Số phút chờ không được âm.")
            values["wait_minutes"] = float(wait_minutes) if wait_minutes is not None else None
        if actual_minutes is not _UNSET:
            if actual_minutes is not None and row["status"] != "completed":
                raise ValueError("Chỉ cập nhật thời lượng thực tế cho chuyến đã hoàn tất.")
            if actual_minutes is not None and float(actual_minutes) < 0:
                raise ValueError("Thời lượng thực tế không được âm.")
            values["actual_minutes"] = float(actual_minutes) if actual_minutes is not None else None
        if notes is not _UNSET:
            values["notes"] = notes
        if route_label is not _UNSET and route_label:
            values["route_label"] = str(route_label).strip()
        if primary_route_code is not _UNSET:
            values["primary_route_code"] = primary_route_code

        conn.execute(update(trips).where(trips.c.id == trip_id).values(**values))
        updated = dict(conn.execute(select(trips).where(trips.c.id == trip_id)).mappings().one())
        return _attach_legs(conn, updated)


def clone_trip_as_planned(
    engine: Engine,
    user_id: int,
    source_trip_id: int,
) -> dict[str, Any]:
    """Tạo nhanh một chuyến dự kiến mới từ một chuyến đã lưu ('Đi lại chuyến này')."""
    source = get_trip(engine, user_id, source_trip_id)
    if source is None:
        raise ValueError("Không tìm thấy chuyến gốc để lặp lại.")
    now = now_vn()
    planned_min = source.get("planned_minutes")
    target_dt = (
        now + timedelta(minutes=float(planned_min))
        if (planned_min is not None and float(planned_min) > 0)
        else None
    )
    cloned_legs = [
        {
            "leg_order": l["leg_order"],
            "mode": l["mode"],
            "route_code": l.get("route_code"),
            "from_stop_code": l.get("from_stop_code"),
            "from_stop_name": l["from_stop_name"],
            "to_stop_code": l.get("to_stop_code"),
            "to_stop_name": l["to_stop_name"],
            "planned_minutes": l.get("planned_minutes"),
            "wait_minutes": l.get("wait_minutes"),
            "planned_fare_vnd": l.get("planned_fare_vnd"),
            "is_transfer": bool(l.get("is_transfer", False)),
        }
        for l in source.get("legs", [])
    ]
    return create_manual_trip(
        engine=engine,
        user_id=user_id,
        route_label=source["route_label"],
        origin_name=source["origin_name"],
        dest_name=source["dest_name"],
        primary_route_code=source.get("primary_route_code"),
        origin_stop_code=source.get("origin_stop_code"),
        dest_stop_code=source.get("dest_stop_code"),
        route_signature=source.get("route_signature"),
        status="planned",
        travel_mode=source.get("travel_mode") or "normal",
        day_type="weekend" if now.weekday() >= 5 else "weekday",
        target_arrival_at=target_dt,
        recommended_departure_at=now,
        planned_minutes=planned_min,
        planned_fare_vnd=source.get("planned_fare_vnd"),
        planned_transfers=source.get("planned_transfers"),
        notes=f"Đi lại từ chuyến #{source['id']}",
        legs=cloned_legs,
        data_source="real",
    )


def delete_trip(engine: Engine, user_id: int, trip_id: int) -> bool:
    """Xóa chuyến đi cùng toàn bộ các chặng trip_legs liên quan (kiểm tra quyền sở hữu)."""
    with engine.begin() as conn:
        row = conn.execute(select(trips.c.user_id).where(trips.c.id == trip_id)).first()
        if row is None:
            return False
        if int(row[0]) != int(user_id):
            raise PermissionError("Bạn không có quyền xóa chuyến đi của người dùng khác.")
        conn.execute(delete(trip_legs).where(trip_legs.c.trip_id == trip_id))
        conn.execute(delete(trips).where(trips.c.id == trip_id))
        return True
