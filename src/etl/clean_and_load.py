"""M03: Dùng Pandas chuẩn hóa dữ liệu Project-CK và nhập idempotent vào PostgreSQL/SQLAlchemy."""

from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import Engine, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from src.data_catalog import SAMPLE_DIR, is_valid_hcmc_coord
from src.db import fares, init_db, route_edges, route_stops, routes, stops

ROUTE_DISPLAY_NAMES: dict[str, str] = {
    "M1": "Tuyến Metro số 1 (Bến Thành – Bến xe Suối Tiên)",
    "153": "Xe buýt điện 153 (Bến tàu thủy Bình An – Liên Phường)",
    "153_DI": "Xe buýt 153 (Chiều đi: Bình An → Global City)",
    "153_VE": "Xe buýt 153 (Chiều về: Global City → Bình An)",
    "154": "Xe buýt 154 (Dạ Cầu Sài Gòn – Chung cư Bình Khánh)",
    "154_DI": "Xe buýt 154 (Chiều đi: Dạ Cầu Sài Gòn → Bình Khánh)",
    "154_VE": "Xe buýt 154 (Chiều về: Bình Khánh → Dạ Cầu Sài Gòn)",
    "155": "Xe buýt 155 (Tuyến nhánh Bến Thành)",
    "155_VONG": "Xe buýt 155 (Vòng Bến Thành – ĐH Luật – Hàm Nghi)",
    "156V": "Xe buýt 156V (Công viên 23/9 – Ga Hòa Hưng)",
    "156V_VONG": "Xe buýt 156V (Vòng Bến Thành – Tao Đàn – Ga Hòa Hưng)",
}


def normalize_route_code(value: Any) -> str:
    """Chuẩn hóa mã tuyến: bỏ khoảng trắng thừa, viết hoa chữ cái."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    cleaned = re.sub(r"\s+", "", str(value).strip())
    return unicodedata.normalize("NFC", cleaned).upper()


def normalize_stop_name(value: Any) -> str:
    """Chuẩn hóa tên trạm: NFC Unicode, gom khoảng trắng thừa, giữ nguyên ngữ nghĩa."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    text = unicodedata.normalize("NFC", str(value).strip())
    return re.sub(r"\s+", " ", text)


def clean_metro_stations(sample_dir: Path = SAMPLE_DIR) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Đọc và chuẩn hóa 14 ga Metro số 1 từ metro_14_ga.geojson bằng Pandas."""
    geo_path = sample_dir / "metro_14_ga.geojson"
    raw = json.loads(geo_path.read_text(encoding="utf-8"))
    source_url = raw.get("source_url", "")

    records: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for idx, feat in enumerate(raw.get("features", []), start=1):
        props = feat.get("properties", {})
        coords = feat.get("geometry", {}).get("coordinates", [])
        stop_code = normalize_route_code(props.get("id"))
        stop_name = normalize_stop_name(props.get("name"))
        seq = props.get("sequence")
        lon = coords[0] if len(coords) >= 2 else None
        lat = coords[1] if len(coords) >= 2 else None

        if not stop_code or not stop_name or not is_valid_hcmc_coord(lat, lon):
            errors.append(
                {
                    "source": "metro_14_ga.geojson",
                    "row": idx,
                    "reason": "Thiếu mã/tên ga hoặc tọa độ ngoài phạm vi TP.HCM",
                    "raw": props,
                }
            )
            continue

        records.append(
            {
                "stop_code": stop_code,
                "stop_name": stop_name,
                "mode": "metro",
                "lat": float(lat),
                "lon": float(lon),
                "station_sequence": int(seq) if seq is not None else idx,
                "is_routable": True,
                "source_url": source_url,
            }
        )

    df = pd.DataFrame(records)
    if not df.empty:
        dup_mask = df.duplicated(subset=["stop_code"], keep="first")
        for _, bad in df[dup_mask].iterrows():
            errors.append(
                {
                    "source": "metro_14_ga.geojson",
                    "row": bad["stop_code"],
                    "reason": "Trùng mã ga Metro",
                }
            )
        df = df[~dup_mask].sort_values("station_sequence").reset_index(drop=True)
    return df, errors


def clean_bus_stop_orders(
    sample_dir: Path = SAMPLE_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame, list[dict[str, Any]]]:
    """Đọc và chuẩn hóa 178 dòng thứ tự trạm buýt bằng Pandas."""
    csv_path = sample_dir / "thu_tu_tram_xe_buyt.csv"
    src_meta_path = sample_dir / "nguon_xe_buyt.json"
    src_meta = json.loads(src_meta_path.read_text(encoding="utf-8"))
    authority_url = src_meta.get("authority_route_lookup", "")

    df_raw = pd.read_csv(csv_path, dtype=str, encoding="utf-8-sig")
    errors: list[dict[str, Any]] = []
    cleaned_rows: list[dict[str, Any]] = []

    for idx, row in df_raw.iterrows():
        route_code = normalize_route_code(row.get("route_ref"))
        direction = str(row.get("direction", "")).strip()
        stop_name = normalize_stop_name(row.get("stop_name"))
        occ_id = normalize_route_code(row.get("stop_occurrence_id"))
        source_url = str(row.get("source_url", "")).strip() or authority_url

        try:
            seq = int(str(row.get("sequence", "")).strip())
            if seq < 1:
                raise ValueError("sequence < 1")
        except (ValueError, TypeError):
            errors.append(
                {
                    "source": "thu_tu_tram_xe_buyt.csv",
                    "row": int(idx) + 2,
                    "reason": "Thứ tự trạm (sequence) không hợp lệ",
                    "raw": row.to_dict(),
                }
            )
            continue

        if not route_code or direction == "" or not stop_name or not occ_id:
            errors.append(
                {
                    "source": "thu_tu_tram_xe_buyt.csv",
                    "row": int(idx) + 2,
                    "reason": "Thiếu route_ref, direction, stop_occurrence_id hoặc stop_name",
                    "raw": row.to_dict(),
                }
            )
            continue

        cleaned_rows.append(
            {
                "route_code": route_code,
                "direction": direction,
                "sequence": seq,
                "stop_occurrence_id": occ_id,
                "stop_code": None,
                "stop_name": stop_name,
                "source_url": source_url,
            }
        )

    df_orders = pd.DataFrame(cleaned_rows)
    if not df_orders.empty:
        dup_mask = df_orders.duplicated(subset=["route_code", "direction", "sequence"], keep="first")
        for _, bad in df_orders[dup_mask].iterrows():
            errors.append(
                {
                    "source": "thu_tu_tram_xe_buyt.csv",
                    "row": bad["stop_occurrence_id"],
                    "reason": "Trùng bộ khóa (route_code, direction, sequence)",
                }
            )
        df_orders = df_orders[~dup_mask].sort_values(
            ["route_code", "direction", "sequence"]
        ).reset_index(drop=True)

    # Tạo bảng tuyến tra cứu (153, 154, 155, 156V)
    lookup_routes = []
    if not df_orders.empty:
        for rcode in sorted(df_orders["route_code"].unique()):
            lookup_routes.append(
                {
                    "route_code": rcode,
                    "bus_ref": rcode,
                    "route_name": ROUTE_DISPLAY_NAMES.get(rcode, f"Xe buýt {rcode}"),
                    "mode": "bus",
                    "direction": "0/1",
                    "wait_min": None,
                    "is_routable": False,
                    "source_url": authority_url,
                    "data_label": "official_or_collected",
                }
            )
    df_lookup_routes = pd.DataFrame(lookup_routes)
    return df_orders, df_lookup_routes, errors


def clean_multimodal_network(
    sample_dir: Path = SAMPLE_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, list[dict[str, Any]]]:
    """Đọc và chuẩn hóa đồ thị đa phương thức (tuyến, trạm, cạnh, vé buýt) bằng Pandas."""
    mm_path = sample_dir / "do_thi_da_phuong_thuc.json"
    mm = json.loads(mm_path.read_text(encoding="utf-8"))
    source_note = mm.get("metadata", {}).get("source_note", "do_thi_da_phuong_thuc.json")

    errors: list[dict[str, Any]] = []

    # 1. Routes
    route_rows: list[dict[str, Any]] = []
    for raw_code, info in mm.get("routes", {}).items():
        rcode = normalize_route_code(raw_code)
        mode = str(info.get("mode", "")).strip().lower()
        if mode not in ("metro", "bus"):
            errors.append({"source": "do_thi_da_phuong_thuc.json:routes", "row": raw_code, "reason": "mode không hợp lệ"})
            continue
        direction = "2-chieu"
        if rcode.endswith("_DI"):
            direction = "DI"
        elif rcode.endswith("_VE"):
            direction = "VE"
        elif rcode.endswith("_VONG"):
            direction = "VONG"
        route_rows.append(
            {
                "route_code": rcode,
                "bus_ref": normalize_route_code(info.get("bus_ref")) if info.get("bus_ref") else None,
                "route_name": ROUTE_DISPLAY_NAMES.get(rcode, rcode),
                "mode": mode,
                "direction": direction,
                "wait_min": float(info["wait_min"]) if info.get("wait_min") is not None else None,
                "is_routable": True,
                "source_url": source_note,
                "data_label": "sample_estimate" if mode == "bus" else "official_or_collected",
            }
        )
    df_routes = pd.DataFrame(route_rows)
    valid_routes = set(df_routes["route_code"]) if not df_routes.empty else set()

    # 2. Stops (nodes)
    stop_rows: list[dict[str, Any]] = []
    for idx, node in enumerate(mm.get("nodes", []), start=1):
        scode = normalize_route_code(node.get("id"))
        sname = normalize_stop_name(node.get("name"))
        mode = str(node.get("mode") or ("metro" if scode.startswith("M1-") else "bus")).strip().lower()
        lat = node.get("lat")
        lon = node.get("lon")
        if not scode or not sname or not is_valid_hcmc_coord(lat, lon):
            errors.append(
                {
                    "source": "do_thi_da_phuong_thuc.json:nodes",
                    "row": idx,
                    "reason": "Thiếu thông tin đỉnh hoặc tọa độ ngoài phạm vi TP.HCM",
                    "raw": node,
                }
            )
            continue
        stop_rows.append(
            {
                "stop_code": scode,
                "stop_name": sname,
                "mode": mode,
                "lat": float(lat),
                "lon": float(lon),
                "station_sequence": int(node["sequence"]) if node.get("sequence") is not None else None,
                "is_routable": True,
                "source_url": source_note,
            }
        )
    df_stops = pd.DataFrame(stop_rows).drop_duplicates(subset=["stop_code"], keep="first").reset_index(drop=True)
    valid_stops = set(df_stops["stop_code"]) if not df_stops.empty else set()

    # 3. Edges (kiểm tra khóa hai đầu cạnh và khóa tuyến)
    edge_rows: list[dict[str, Any]] = []
    for idx, edge in enumerate(mm.get("edges", []), start=1):
        u = normalize_route_code(edge.get("from"))
        v = normalize_route_code(edge.get("to"))
        mode = str(edge.get("mode", "")).strip().lower()
        rcode = normalize_route_code(edge.get("route_id")) if edge.get("route_id") else None
        bus_ref = normalize_route_code(edge.get("bus_ref")) if edge.get("bus_ref") else None
        minutes = edge.get("minutes")

        if u not in valid_stops or v not in valid_stops:
            errors.append(
                {
                    "source": "do_thi_da_phuong_thuc.json:edges",
                    "row": idx,
                    "reason": f"Đỉnh đầu/cuối không tồn tại trong bảng stops: {u} -> {v}",
                }
            )
            continue
        if mode not in ("metro", "bus", "walk"):
            errors.append(
                {
                    "source": "do_thi_da_phuong_thuc.json:edges",
                    "row": idx,
                    "reason": f"Mode cạnh không hợp lệ: {mode}",
                }
            )
            continue
        if mode != "walk" and (not rcode or rcode not in valid_routes):
            errors.append(
                {
                    "source": "do_thi_da_phuong_thuc.json:edges",
                    "row": idx,
                    "reason": f"route_code không tồn tại trong bảng routes: {rcode}",
                }
            )
            continue
        try:
            minutes_f = float(minutes)
            if not math.isfinite(minutes_f) or minutes_f < 0:
                raise ValueError("negative or non-finite")
        except (TypeError, ValueError):
            errors.append(
                {
                    "source": "do_thi_da_phuong_thuc.json:edges",
                    "row": idx,
                    "reason": f"minutes không hợp lệ: {minutes}",
                }
            )
            continue

        edge_key = f"{u}|{v}|{mode}|{rcode or 'WALK'}"
        edge_rows.append(
            {
                "edge_key": edge_key,
                "from_stop_code": u,
                "to_stop_code": v,
                "mode": mode,
                "route_code": rcode,
                "bus_ref": bus_ref,
                "minutes": minutes_f,
                "distance_m": float(edge["distance_m_straight"]) if edge.get("distance_m_straight") is not None else None,
                "minutes_source": edge.get("minutes_source") or "sample_multimodal_graph",
                "data_label": "sample_estimate",
            }
        )
    df_edges = pd.DataFrame(edge_rows)
    if not df_edges.empty:
        dup_edges = df_edges.duplicated(subset=["edge_key"], keep="first")
        for _, bad in df_edges[dup_edges].iterrows():
            errors.append(
                {
                    "source": "do_thi_da_phuong_thuc.json:edges",
                    "row": bad["edge_key"],
                    "reason": "Trùng cạnh trong đồ thị",
                }
            )
        df_edges = df_edges[~dup_edges].reset_index(drop=True)

    # 4. Flat bus fares (áp dụng cho cả cash và cashless để định tuyến nhất quán)
    fare_rows: list[dict[str, Any]] = []
    for raw_code, rule in mm.get("fares", {}).items():
        rcode = normalize_route_code(raw_code)
        if rule.get("type") != "flat":
            continue
        if rcode not in valid_routes:
            errors.append(
                {
                    "source": "do_thi_da_phuong_thuc.json:fares",
                    "row": raw_code,
                    "reason": f"Tuyến vé không tồn tại: {rcode}",
                }
            )
            continue
        amount = int(rule["amount"])
        note = str(rule.get("source", source_note))
        for payment in ("cashless", "cash"):
            fare_rows.append(
                {
                    "fare_key": f"{rcode}|{payment}|*|*",
                    "route_code": rcode,
                    "fare_type": "flat",
                    "payment_method": payment,
                    "origin_stop_code": None,
                    "dest_stop_code": None,
                    "amount_vnd": amount,
                    "source_note": note,
                }
            )
    df_bus_fares = pd.DataFrame(fare_rows)
    return df_routes, df_stops, df_edges, df_bus_fares, errors


def clean_metro_fares(
    sample_dir: Path = SAMPLE_DIR,
    valid_metro_stops: set[str] | None = None,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Chuyển bảng vé Metro 14x14 (cash và cashless) thành các dòng cặp ga bằng Pandas."""
    fare_path = sample_dir / "metro_fares.json"
    raw = json.loads(fare_path.read_text(encoding="utf-8"))
    source_note = (
        f"QĐ {raw.get('decision', '5327/QĐ-UBND')} | "
        f"{raw.get('cash_table_source', '')}"
    )

    records: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for payment in ("cash", "cashless"):
        matrix = raw.get(payment, {})
        if not matrix:
            errors.append({"source": "metro_fares.json", "row": payment, "reason": "Thiếu bảng giá vé"})
            continue
        df_mat = pd.DataFrame.from_dict(matrix, orient="index")
        df_mat.index.name = "origin_stop_code"
        df_long = df_mat.reset_index().melt(
            id_vars=["origin_stop_code"],
            var_name="dest_stop_code",
            value_name="amount_vnd",
        )
        for _, row in df_long.iterrows():
            origin = normalize_route_code(row["origin_stop_code"])
            dest = normalize_route_code(row["dest_stop_code"])
            amount = row["amount_vnd"]
            if valid_metro_stops is not None and (origin not in valid_metro_stops or dest not in valid_metro_stops):
                errors.append(
                    {
                        "source": "metro_fares.json",
                        "row": f"{payment}:{origin}->{dest}",
                        "reason": "Mã ga không nằm trong danh sách 14 ga Metro hợp lệ",
                    }
                )
                continue
            if pd.isna(amount) or int(amount) < 0:
                errors.append(
                    {
                        "source": "metro_fares.json",
                        "row": f"{payment}:{origin}->{dest}",
                        "reason": "Giá vé thiếu hoặc âm",
                    }
                )
                continue
            records.append(
                {
                    "fare_key": f"M1|{payment}|{origin}|{dest}",
                    "route_code": "M1",
                    "fare_type": "od",
                    "payment_method": payment,
                    "origin_stop_code": origin,
                    "dest_stop_code": dest,
                    "amount_vnd": int(amount),
                    "source_note": source_note,
                }
            )

    df_fares = pd.DataFrame(records).drop_duplicates(subset=["fare_key"], keep="first").reset_index(drop=True)
    return df_fares, errors


def _upsert_rows(conn, table, rows: list[dict[str, Any]], conflict_cols: list[str]) -> int:
    """Thực hiện UPSERT tương thích PostgreSQL và SQLite để chạy lại giữ nguyên số bản ghi."""
    if not rows:
        return 0
    dialect = conn.dialect.name
    insert_fn = pg_insert if dialect == "postgresql" else sqlite_insert
    update_cols = [c.name for c in table.columns if c.name not in conflict_cols and c.name != "id"]

    stmt = insert_fn(table).values(rows)
    set_mapping = {col: getattr(stmt.excluded, col) for col in update_cols}
    stmt = stmt.on_conflict_do_update(index_elements=conflict_cols, set_=set_mapping)
    conn.execute(stmt)
    return len(rows)


def load_snapshot_to_db(engine: Engine, sample_dir: Path = SAMPLE_DIR) -> dict[str, Any]:
    """Chạy toàn bộ pipeline làm sạch (Pandas) và nhập idempotent vào cơ sở dữ liệu."""
    init_db(engine)

    all_errors: list[dict[str, Any]] = []

    df_metro_stops, err1 = clean_metro_stations(sample_dir)
    all_errors.extend(err1)

    df_bus_orders, df_lookup_routes, err2 = clean_bus_stop_orders(sample_dir)
    all_errors.extend(err2)

    df_mm_routes, df_mm_stops, df_edges, df_bus_fares, err3 = clean_multimodal_network(sample_dir)
    all_errors.extend(err3)

    valid_metro_ids = set(df_metro_stops["stop_code"])
    df_metro_fares, err4 = clean_metro_fares(sample_dir, valid_metro_stops=valid_metro_ids)
    all_errors.extend(err4)

    # Gộp routes (routable + lookup-only), ưu tiên bản ghi routable nếu trùng mã
    df_all_routes = pd.DataFrame(
        df_mm_routes.to_dict(orient="records") + df_lookup_routes.to_dict(orient="records")
    ).drop_duplicates(subset=["route_code"], keep="first")

    # Gộp stops (metro geojson + multimodal nodes), giữ đủ station_sequence và tọa độ
    df_all_stops = pd.DataFrame(
        df_metro_stops.to_dict(orient="records") + df_mm_stops.to_dict(orient="records")
    ).drop_duplicates(subset=["stop_code"], keep="first")

    # Thứ tự ga Metro cho bảng tra cứu route_stops (ngoài 178 dòng buýt)
    metro_order_rows = [
        {
            "route_code": "M1",
            "direction": "0",
            "sequence": int(r["station_sequence"]),
            "stop_occurrence_id": f"M1-0-{int(r['station_sequence'])}",
            "stop_code": r["stop_code"],
            "stop_name": r["stop_name"],
            "source_url": r["source_url"],
        }
        for _, r in df_metro_stops.iterrows()
    ]
    df_all_route_stops = pd.DataFrame(
        df_bus_orders.to_dict(orient="records") + metro_order_rows
    )

    df_all_fares = pd.DataFrame(
        df_metro_fares.to_dict(orient="records") + df_bus_fares.to_dict(orient="records")
    )

    # Chuyển NaN -> None trước khi nhập SQLAlchemy
    def to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
        if df.empty:
            return []
        return df.astype(object).where(pd.notna(df), None).to_dict(orient="records")

    with engine.begin() as conn:
        _upsert_rows(conn, routes, to_records(df_all_routes), ["route_code"])
        _upsert_rows(conn, stops, to_records(df_all_stops), ["stop_code"])
        _upsert_rows(conn, route_stops, to_records(df_all_route_stops), ["stop_occurrence_id"])
        _upsert_rows(conn, route_edges, to_records(df_edges), ["edge_key"])
        _upsert_rows(conn, fares, to_records(df_all_fares), ["fare_key"])

        counts = {
            "routes_total": conn.execute(select(func.count()).select_from(routes)).scalar_one(),
            "stops_total": conn.execute(select(func.count()).select_from(stops)).scalar_one(),
            "metro_stops": conn.execute(
                select(func.count()).select_from(stops).where(stops.c.mode == "metro")
            ).scalar_one(),
            "bus_graph_stops": conn.execute(
                select(func.count()).select_from(stops).where(stops.c.mode == "bus")
            ).scalar_one(),
            "bus_route_stops": conn.execute(
                select(func.count())
                .select_from(route_stops)
                .where(route_stops.c.route_code != "M1")
            ).scalar_one(),
            "metro_route_stops": conn.execute(
                select(func.count())
                .select_from(route_stops)
                .where(route_stops.c.route_code == "M1")
            ).scalar_one(),
            "route_edges_total": conn.execute(select(func.count()).select_from(route_edges)).scalar_one(),
            "fares_total": conn.execute(select(func.count()).select_from(fares)).scalar_one(),
            "metro_fares_total": conn.execute(
                select(func.count()).select_from(fares).where(fares.c.route_code == "M1")
            ).scalar_one(),
        }

    return {
        "counts": counts,
        "errors": all_errors,
        "error_count": len(all_errors),
    }
