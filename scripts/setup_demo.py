"""M12/M13: Khởi tạo schema, nhập dữ liệu mạng lưới và tạo dữ liệu minh họa tách biệt (idempotent)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import Engine, and_, func, select

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.db import DEFAULT_TZ, get_engine, init_db, trips
from src.etl import load_snapshot_to_db
from src.services.auth import ensure_demo_users
from src.services.route_planner import compare_route_options
from src.services.trip_manager import create_manual_trip, save_favorite_route


def seed_demo_data(engine: Engine) -> dict[str, int]:
    """
    Khởi tạo dữ liệu demo idempotent cho 2 tài khoản Huy & Hoàng.
    Mọi chuyến mẫu đều gắn nhãn data_source='demo_sample' để tách biệt với nhật ký thực tế ('real').
    """
    init_db(engine)
    etl_report = load_snapshot_to_db(engine)
    demo_users = ensure_demo_users(engine)
    user_map = {u["username"]: u for u in demo_users}

    plan_huy = compare_route_options(engine, "B153_BINH_AN_DI", "M1-01", payment_method="cashless")
    opt_huy = plan_huy["options"][0]
    plan_hoang = compare_route_options(engine, "B154_BINH_KHANH", "B156V_GA_HOA_HUNG", payment_method="cashless")
    opt_hoang = plan_hoang["options"][0]

    # Lưu hành trình quen thuộc
    huy_id = user_map["huy"]["id"]
    hoang_id = user_map["hoang"]["id"]
    save_favorite_route(
        engine,
        huy_id,
        label="Nhà → Trường (Bình An → Bến Thành)",
        origin_stop_code="B153_BINH_AN_DI",
        dest_stop_code="M1-01",
        preferred_criterion="time",
        payment_method="cashless",
        default_arrival_time="07:30",
        route_signature=opt_huy["route_signature"],
        notes="Hành trình đi học buổi sáng bằng Buýt 153 + Metro số 1",
    )
    save_favorite_route(
        engine,
        hoang_id,
        label="Bình Khánh → Ga Hòa Hưng",
        origin_stop_code="B154_BINH_KHANH",
        dest_stop_code="B156V_GA_HOA_HUNG",
        preferred_criterion="time",
        payment_method="cashless",
        default_arrival_time="08:00",
        route_signature=opt_hoang["route_signature"],
        notes="Hành trình đa phương thức 154 + Metro 1 + 156V",
    )

    seeded_trips = 0

    # Chỉ seed chuyến demo_sample cho Huy nếu chưa có (idempotent)
    with engine.connect() as conn:
        huy_demo_cnt = conn.execute(
            select(func.count())
            .select_from(trips)
            .where(and_(trips.c.user_id == huy_id, trips.c.data_source == "demo_sample"))
        ).scalar_one()

    if huy_demo_cnt == 0:
        # 11 chuyến buổi sáng (T2-T6) có trung vị = 34.0 phút và P90 = 45.0 phút (khớp đúng ví dụ tài liệu!)
        # Gồm cả 1 chuyến vé 0 đồng (miễn phí/thẻ sinh viên) và 1 chuyến chưa ghi tiền (None)
        sample_durations = [28.0, 30.0, 31.0, 32.0, 33.0, 34.0, 36.0, 38.0, 40.0, 45.0, 48.0]
        sample_fares: list[int | None] = [
            11000, 11000, 11000, 0, 11000, 11000, None, 11000, 12000, 11000, 11000
        ]
        sample_waits = [4.0, 5.0, 6.0, 5.5, 7.0, 8.0, 8.5, 9.0, 10.0, 13.0, 15.0]
        sample_notes = [
            "Trời nắng, xe 153 đến sớm",
            "Đi thuận lợi, nối tàu ngay",
            "Chờ buýt bình thường",
            "Áp dụng vé ưu đãi 0 đồng (minh họa vé 0 đ)",
            "Đông nhẹ giờ cao điểm",
            "Chuyến điển hình buổi sáng",
            "Quên ghi tiền vé (minh họa chưa ghi tiền)",
            "Kẹt nhẹ cầu Sài Gòn",
            "Chờ xe 153 hơi lâu",
            "Mưa nhẹ, trễ xe buýt",
            "Mưa lớn giờ cao điểm sáng",
        ]
        base_day = datetime(2026, 11, 2, 6, 55, tzinfo=DEFAULT_TZ)  # Thứ Hai
        day_offsets = [0, 1, 2, 3, 4, 7, 8, 9, 10, 11, 14]  # Toàn bộ là ngày thường (T2-T6)

        for idx, dur in enumerate(sample_durations):
            s_dt = base_day + timedelta(days=day_offsets[idx])
            e_dt = s_dt + timedelta(minutes=dur)
            target_dt = s_dt.replace(hour=7, minute=30)
            create_manual_trip(
                engine=engine,
                user_id=huy_id,
                route_label="Nhà → Trường (Bình An → Bến Thành)",
                origin_stop_code="B153_BINH_AN_DI",
                origin_name=plan_huy["start_name"],
                dest_stop_code="M1-01",
                dest_name=plan_huy["goal_name"],
                route_signature=opt_huy["route_signature"],
                primary_route_code="153_DI",
                status="completed",
                travel_mode="normal",
                day_type="weekday",
                target_arrival_at=target_dt,
                started_at=s_dt,
                ended_at=e_dt,
                planned_minutes=opt_huy["minutes"],
                planned_fare_vnd=opt_huy["fare_vnd"],
                planned_transfers=opt_huy["transfers"],
                actual_minutes=dur,
                wait_minutes=sample_waits[idx],
                actual_fare_vnd=sample_fares[idx],
                notes=sample_notes[idx],
                legs=opt_huy["legs"],
                data_source="demo_sample",
            )
            seeded_trips += 1

    # Seed 5 chuyến mẫu cho Hoàng (kiểm tra cô lập dữ liệu 2 tài khoản)
    with engine.connect() as conn:
        hoang_demo_cnt = conn.execute(
            select(func.count())
            .select_from(trips)
            .where(and_(trips.c.user_id == hoang_id, trips.c.data_source == "demo_sample"))
        ).scalar_one()

    if hoang_demo_cnt == 0:
        hoang_durs = [49.0, 52.0, 54.0, 58.0, 63.0]
        base_h = datetime(2026, 11, 9, 7, 5, tzinfo=DEFAULT_TZ)
        for idx, dur in enumerate(hoang_durs):
            s_dt = base_h + timedelta(days=idx)
            e_dt = s_dt + timedelta(minutes=dur)
            create_manual_trip(
                engine=engine,
                user_id=hoang_id,
                route_label="Bình Khánh → Ga Hòa Hưng",
                origin_stop_code="B154_BINH_KHANH",
                origin_name=plan_hoang["start_name"],
                dest_stop_code="B156V_GA_HOA_HUNG",
                dest_name=plan_hoang["goal_name"],
                route_signature=opt_hoang["route_signature"],
                primary_route_code="154_VE",
                status="completed",
                travel_mode="normal",
                day_type="weekday",
                target_arrival_at=s_dt.replace(hour=8, minute=0),
                started_at=s_dt,
                ended_at=e_dt,
                planned_minutes=opt_hoang["minutes"],
                planned_fare_vnd=opt_hoang["fare_vnd"],
                planned_transfers=opt_hoang["transfers"],
                actual_minutes=dur,
                wait_minutes=8.0 + idx,
                actual_fare_vnd=17000,
                notes=f"Chuyến minh họa #{idx + 1} của Hoàng",
                legs=opt_hoang["legs"],
                data_source="demo_sample",
            )
            seeded_trips += 1

    return {
        "etl_stops": etl_report["counts"]["stops_total"],
        "etl_bus_route_stops": etl_report["counts"]["bus_route_stops"],
        "etl_edges": etl_report["counts"]["route_edges_total"],
        "seeded_demo_trips": seeded_trips,
    }


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Khởi tạo DB, nhập dữ liệu mạng lưới và seed mẫu demo")
    parser.add_argument("--database-url", help="URL cơ sở dữ liệu (mặc định từ DATABASE_URL hoặc SQLite cục bộ)")
    args = parser.parse_args()

    engine = get_engine(args.database_url)
    summary = seed_demo_data(engine)
    print(f"Hoàn tất setup_demo trên dialect={engine.dialect.name}: {summary}")


if __name__ == "__main__":
    main()
