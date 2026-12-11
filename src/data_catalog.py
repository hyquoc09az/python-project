"""M01: Kiểm kê nguồn dữ liệu, kiểm tra phạm vi tra cứu vs tìm đường và đối chiếu schema."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT_DIR / "data" / "sample"
CATALOG_DIR = ROOT_DIR / "data" / "catalog"

HCMC_LAT_BOUNDS = (10.55, 11.15)
HCMC_LON_BOUNDS = (106.35, 107.05)


@dataclass(frozen=True)
class SourceRecord:
    file_path: str
    category: str
    source_url: str
    retrieved_date: str
    usable_fields: list[str]
    capability: str  # "routing_and_lookup" | "lookup_only" | "fare_table" | "simulation_only"
    data_label: str  # "official_or_collected" | "sample_estimate" | "simulated"
    notes: str


def is_valid_hcmc_coord(lat: Any, lon: Any) -> bool:
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False
    return (
        HCMC_LAT_BOUNDS[0] <= lat_f <= HCMC_LAT_BOUNDS[1]
        and HCMC_LON_BOUNDS[0] <= lon_f <= HCMC_LON_BOUNDS[1]
    )


def build_source_catalog(sample_dir: Path = SAMPLE_DIR) -> list[SourceRecord]:
    """Lập danh mục nguồn dữ liệu chốt cho bản demo Project-CK."""
    nguon_bus = json.loads((sample_dir / "nguon_xe_buyt.json").read_text(encoding="utf-8"))
    metro_geo = json.loads((sample_dir / "metro_14_ga.geojson").read_text(encoding="utf-8"))
    metro_fares = json.loads((sample_dir / "metro_fares.json").read_text(encoding="utf-8"))
    bus_date = nguon_bus.get("date", "2026-11-05")
    fare_date = metro_fares.get("retrieved_on", "2026-11-22")

    return [
        SourceRecord(
            file_path="data/sample/metro_14_ga.geojson",
            category="metro_stations",
            source_url=metro_geo.get("source_url", ""),
            retrieved_date="2026-11-05",
            usable_fields=["id", "name", "sequence", "mode", "coordinates[lon,lat]"],
            capability="routing_and_lookup",
            data_label="official_or_collected",
            notes="14 ga Metro số 1 (M1-01..M1-14); tọa độ tâm ga, chưa phải tọa độ cửa ga.",
        ),
        SourceRecord(
            file_path="data/sample/do_thi_metro.json",
            category="metro_graph",
            source_url=metro_geo.get("source_url", ""),
            retrieved_date="2026-11-05",
            usable_fields=["nodes(id,name,lat,lon,sequence,mode)", "edges(from,to,mode,route_id,distance_m_straight,minutes,minutes_source)"],
            capability="routing_and_lookup",
            data_label="sample_estimate",
            notes="14 ga và 26 cạnh có hướng; thời gian cạnh ước tính theo khoảng cách thẳng / 35 km/h + 30s.",
        ),
        SourceRecord(
            file_path="data/sample/metro_fares.json",
            category="metro_fares",
            source_url=f"{metro_fares.get('cash_table_source', '')} ; {metro_fares.get('cashless_discount_source', '')}",
            retrieved_date=fare_date,
            usable_fields=["decision", "currency", "cash[origin][dest]", "cashless[origin][dest]"],
            capability="fare_table",
            data_label="official_or_collected",
            notes="Bảng vé 14x14 ga theo QĐ 5327/QĐ-UBND (tiền mặt) và thông báo HURC1 20/01/2025 (không tiền mặt giảm 1.000đ).",
        ),
        SourceRecord(
            file_path="data/sample/thu_tu_tram_xe_buyt.csv",
            category="bus_stop_sequence",
            source_url=nguon_bus.get("authority_route_lookup", ""),
            retrieved_date=bus_date,
            usable_fields=["route_ref", "direction", "sequence", "stop_occurrence_id", "stop_name", "source_url"],
            capability="lookup_only",
            data_label="official_or_collected",
            notes="178 dòng thứ tự trạm thuộc 6 tổ hợp tuyến–chiều (153: 0/1, 154: 0/1, 155: 0, 156V: 0). Thiếu tọa độ và thời gian cạnh nên chỉ dùng tra cứu.",
        ),
        SourceRecord(
            file_path="data/sample/nguon_xe_buyt.json",
            category="bus_source_metadata",
            source_url=nguon_bus.get("authority_route_lookup", ""),
            retrieved_date=bus_date,
            usable_fields=["date", "authority_route_lookup", "directions(route_ref,direction,stops_count,source_url)"],
            capability="lookup_only",
            data_label="official_or_collected",
            notes="Danh mục 6 URL Moovit theo từng tuyến–chiều và cổng tra cứu chính thức buyttphcm.com.vn.",
        ),
        SourceRecord(
            file_path="data/sample/do_thi_da_phuong_thuc.json",
            category="multimodal_graph",
            source_url="Tổng hợp từ metro_14_ga.geojson, metro_fares.json và mô hình mẫu Project-CK",
            retrieved_date=fare_date,
            usable_fields=["routes", "waits", "fares", "nodes(id,name,lat,lon)", "edges(from,to,mode,route_id,bus_ref,minutes)"],
            capability="routing_and_lookup",
            data_label="sample_estimate",
            notes="36 đỉnh (14 Metro + 22 buýt thuộc 153, 154, 155, 156V) và 67 cạnh (26 Metro + 23 Bus + 18 Walk). Đủ dữ liệu để tìm đường đa phương thức bản demo.",
        ),
        SourceRecord(
            file_path="data/sample/pilot_bus153_metro1.json",
            category="pilot_case",
            source_url="Dữ liệu thí điểm nhóm Project-CK + metro_fares.json",
            retrieved_date=fare_date,
            usable_fields=["routes", "waits", "fares", "nodes", "edges"],
            capability="routing_and_lookup",
            data_label="sample_estimate",
            notes="Ca đối chiếu Bến tàu thủy Bình An → Ga An Phú → Bến Thành (32,5 phút, 11.000đ, 1 lần chuyển).",
        ),
        SourceRecord(
            file_path="data/sample/do_tre_xe_buyt_mo_phong.csv",
            category="bus_delay_simulated",
            source_url="Sinh nội bộ từ data/sample/gia_dinh_mo_phong.json (seed=24)",
            retrieved_date="2026-11-05",
            usable_fields=["observation_id", "route_ref", "hour_local", "minute_local", "period", "weather", "delay_minutes", "delayed", "split", "data_kind"],
            capability="simulation_only",
            data_label="simulated",
            notes="1.152 quan sát mô phỏng (864 train / 288 test) dùng cho Naive Bayes minh họa độ trễ. Luôn gắn nhãn Dữ liệu mô phỏng.",
        ),
        SourceRecord(
            file_path="data/sample/gia_dinh_mo_phong.json",
            category="simulation_assumptions",
            source_url="Tài liệu giả định nội bộ Project-CK",
            retrieved_date="2026-11-05",
            usable_fields=["kind", "seed", "route_refs", "timezone", "periods", "weather_categories", "delay_definition"],
            capability="simulation_only",
            data_label="simulated",
            notes="Ghi nhận công thức sinh dữ liệu trễ mô phỏng cho Naive Bayes.",
        ),
    ]


def audit_dataset(sample_dir: Path = SAMPLE_DIR) -> dict[str, Any]:
    """Kiểm tra tuyến-chiều, tọa độ, điểm nối buýt-Metro và phân loại phạm vi sử dụng."""
    issues: list[str] = []

    # 1. Metro GeoJSON
    metro_geo = json.loads((sample_dir / "metro_14_ga.geojson").read_text(encoding="utf-8"))
    metro_features = metro_geo.get("features", [])
    metro_ids = []
    for feat in metro_features:
        props = feat.get("properties", {})
        coords = feat.get("geometry", {}).get("coordinates", [])
        sid = props.get("id")
        metro_ids.append(sid)
        if len(coords) != 2 or not is_valid_hcmc_coord(coords[1], coords[0]):
            issues.append(f"Tọa độ ga Metro không hợp lệ: {sid}")
    if len(metro_ids) != 14 or len(set(metro_ids)) != 14:
        issues.append(f"Số ga Metro không đúng 14: {len(metro_ids)}")

    # 2. Bus stop sequence CSV
    with (sample_dir / "thu_tu_tram_xe_buyt.csv").open(encoding="utf-8-sig", newline="") as f:
        bus_rows = list(csv.DictReader(f))
    bus_groups: dict[tuple[str, str], list[dict[str, str]]] = {}
    for row in bus_rows:
        key = (row["route_ref"].strip(), row["direction"].strip())
        bus_groups.setdefault(key, []).append(row)

    bus_direction_summary = []
    for (route_ref, direction), rows in sorted(bus_groups.items()):
        seqs = [int(r["sequence"]) for r in rows]
        expected = list(range(1, len(rows) + 1))
        if seqs != expected:
            issues.append(f"Thứ tự trạm không liên tục cho {route_ref} chiều {direction}")
        bus_direction_summary.append(
            {
                "route_ref": route_ref,
                "direction": direction,
                "stop_occurrences": len(rows),
                "unique_stop_names": len({r["stop_name"].strip().casefold() for r in rows}),
                "capability": "lookup_only",
            }
        )

    # 3. Multimodal graph
    mm = json.loads((sample_dir / "do_thi_da_phuong_thuc.json").read_text(encoding="utf-8"))
    node_map = {n["id"]: n for n in mm["nodes"]}
    invalid_nodes = [
        n["id"] for n in mm["nodes"] if not is_valid_hcmc_coord(n.get("lat"), n.get("lon"))
    ]
    if invalid_nodes:
        issues.append(f"Đỉnh đồ thị có tọa độ không hợp lệ: {invalid_nodes}")

    edge_counts = {"metro": 0, "bus": 0, "walk": 0}
    transfers_bus_metro = []
    for e in mm["edges"]:
        mode = e.get("mode")
        if mode in edge_counts:
            edge_counts[mode] += 1
        u, v = e.get("from"), e.get("to")
        if u not in node_map or v not in node_map:
            issues.append(f"Cạnh tham chiếu đỉnh không tồn tại: {u} -> {v}")
        if mode == "walk":
            u_is_metro = u.startswith("M1-")
            v_is_metro = v.startswith("M1-")
            if u_is_metro != v_is_metro:
                transfers_bus_metro.append(
                    {
                        "from_stop": u,
                        "from_name": node_map[u]["name"],
                        "to_stop": v,
                        "to_name": node_map[v]["name"],
                        "minutes": e["minutes"],
                    }
                )

    # 4. Metro fares 14x14
    fares = json.loads((sample_dir / "metro_fares.json").read_text(encoding="utf-8"))
    fare_counts = {}
    for payment in ("cash", "cashless"):
        matrix = fares.get(payment, {})
        pair_count = 0
        for origin in metro_ids:
            row = matrix.get(origin, {})
            for dest in metro_ids:
                val = row.get(dest)
                if val is None or val < 0:
                    issues.append(f"Thiếu hoặc sai giá vé Metro {payment}: {origin}->{dest}")
                else:
                    pair_count += 1
        fare_counts[payment] = pair_count

    return {
        "sources": [asdict(s) for s in build_source_catalog(sample_dir)],
        "scope_classification": {
            "routable_routes": sorted(mm["routes"].keys()),
            "lookup_only_route_directions": bus_direction_summary,
            "simulation_only_files": [
                "data/sample/do_tre_xe_buyt_mo_phong.csv",
                "data/sample/gia_dinh_mo_phong.json",
            ],
        },
        "demo_inventory": {
            "metro_stations_count": len(metro_ids),
            "bus_stop_order_rows": len(bus_rows),
            "bus_route_direction_combos": len(bus_groups),
            "multimodal_nodes_count": len(mm["nodes"]),
            "multimodal_metro_nodes": sum(1 for n in mm["nodes"] if n.get("mode") == "metro"),
            "multimodal_bus_nodes": sum(1 for n in mm["nodes"] if n.get("mode") != "metro"),
            "multimodal_edges_total": len(mm["edges"]),
            "multimodal_edges_by_mode": edge_counts,
            "bus_metro_walk_links": transfers_bus_metro,
            "metro_fare_pairs": fare_counts,
        },
        "validation_issues": issues,
        "schema_alignment_ready": len(issues) == 0,
    }


def export_catalog(
    sample_dir: Path = SAMPLE_DIR,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Xuất tệp JSON danh mục nguồn và kiểm kê để M02/M03 đối chiếu."""
    report = audit_dataset(sample_dir)
    out = output_path or (CATALOG_DIR / "data_sources.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    result = export_catalog()
    inv = result["demo_inventory"]
    print(
        f"M01 audit complete: {inv['metro_stations_count']} ga Metro, "
        f"{inv['bus_stop_order_rows']} dòng thứ tự trạm buýt, "
        f"{inv['multimodal_nodes_count']} đỉnh & {inv['multimodal_edges_total']} cạnh đa phương thức, "
        f"issues={len(result['validation_issues'])}"
    )
