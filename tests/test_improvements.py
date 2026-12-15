"""Kiểm thử hồi quy cho toàn bộ lỗi đã phát hiện (GĐ1–GĐ6) và tính năng nâng cấp."""

from __future__ import annotations

import csv
import json
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import event, update

from scripts.setup_demo import seed_demo_data
from src.db import DEFAULT_TZ, get_engine, init_db, trips
from src.services.auth import authenticate_user, create_session_token, create_user, verify_session_token
from src.services.city_planner import ACTIVE_STOP_STATUS, nearby, network, plan_options
from src.services.dashboard_stats import compute_dashboard_metrics, load_user_trips_df
from src.services.ml_predictor import predict_trip_duration
from src.services.route_planner import compare_route_options
from src.services.service_hours import (
    DATA,
    _departures_index,
    check_legs,
    next_departure_for_stop,
    route_fare_vnd,
)
from src.services.trip_manager import (
    cancel_active_trip,
    clone_trip_as_planned,
    complete_trip,
    create_manual_trip,
    create_planned_trip,
    get_trip,
    is_planned_trip_overdue,
    list_trips,
    split_planned_trips,
    start_trip,
    update_trip,
)
from src.ui.itinerary import _walk_step_icon, render_ml_coaching_card
from src.ui.map_view import build_route_map
from src.ui.page_my_trips import _build_trip_map_option, _parse_geo_code
from src.ui.theme import (
    DESIGN_TOKENS,
    get_tokens,
    is_electric_bus,
    plotly_theme_layout,
    transit_badge_html,
    transit_style,
    wayfinding_strip_html,
)
from src.services.user_places import (
    delete_favorite_place,
    list_favorite_places,
    list_search_history,
    record_search_history,
    save_favorite_place,
)
from src.services.walking import describe_point, distance, places

ROOT = Path(__file__).resolve().parent.parent


class ReviewFixesAndUpgradesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = get_engine("sqlite:///:memory:")
        init_db(self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()

    # Bug #1: Không đề xuất trạm đã hủy / tạm ngưng / chưa khai thác
    def test_inactive_stops_excluded_from_network_and_search(self) -> None:
        _, _, _, by_stop, _ = network()
        inactive_ids = set()
        che_lan_vien_cancelled = []
        with (DATA / "stops.csv").open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                status = (row.get("Status") or "").strip()
                if status != ACTIVE_STOP_STATUS:
                    inactive_ids.add(row["StopId"])
                    if "Chế Lan Viên" in row["Name"] and "Trường Chinh" in row["Street"]:
                        che_lan_vien_cancelled.append((row["StopId"], float(row["Lat"]), float(row["Lng"])))

        self.assertGreaterEqual(len(inactive_ids), 44)
        self.assertEqual(inactive_ids & set(by_stop.keys()), set())

        # Kiểm tra trực tiếp quanh trạm Chế Lan Viên đã hủy trên Trường Chinh
        self.assertTrue(che_lan_vien_cancelled)
        cancelled_id, lat, lng = che_lan_vien_cancelled[0]
        found_near = nearby((lat, lng), datetime(2026, 12, 14, 8, 0, tzinfo=DEFAULT_TZ), online=False)
        self.assertNotIn(cancelled_id, {s["code"] for s in found_near})

        # Không gợi ý tọa độ trạm đã hủy (StopId 175) trong tìm kiếm địa điểm nội bộ
        res, _ = places("Che Lan Vien Truong Chinh", online=False)
        self.assertFalse(any(distance(pt, (lat, lng)) < 1.0 for _, pt in res))

    # Bug #2: Hai điểm cách nhau 33m ưu tiên đi bộ thẳng, không đi Metro/Buýt vòng vèo
    def test_very_close_points_recommend_direct_walk(self) -> None:
        a = ("Điểm A", (10.77060, 106.69738))
        b = ("Điểm B (cách 33m)", (10.77090, 106.69738))
        self.assertAlmostEqual(distance(a[1], b[1]), 33.4, delta=2.0)

        moment = datetime(2026, 12, 14, 8, 30, tzinfo=DEFAULT_TZ)
        opts, err = plan_options(a, b, [], [], moment, backwards=False, online=False)
        self.assertIsNone(err)
        self.assertEqual(len(opts), 1)
        opt = opts[0]
        self.assertTrue(opt["is_direct_walk"])
        self.assertEqual(opt["fare_vnd"], 0)
        self.assertEqual(opt["transfers"], 0)
        self.assertEqual([l["mode"] for l in opt["legs"]], ["walk"])
        self.assertLess(opt["minutes"], 2.0)

    # Bug #3: Đến trạm trước giờ đóng tuyến (21:58 khi đóng 22:00) vẫn kịp lên chuyến cuối
    def test_arriving_before_closing_still_boards_and_closed_shows_next_day(self) -> None:
        legs_ok = [
            dict(mode="metro", route_code="M1", from_stop_name="Bến Thành", wait_minutes=3.0, planned_minutes=12.0)
        ]
        # Đến ga lúc 21:58 (Metro đóng 22:00) -> vẫn kịp lên chuyến cuối lúc 22:00
        err_ok = check_legs(legs_ok, datetime(2026, 12, 14, 21, 58, tzinfo=DEFAULT_TZ))
        self.assertIsNone(err_ok)
        self.assertEqual(legs_ok[0]["board_at"].strftime("%H:%M"), "22:00")

        # Đến ga lúc 22:05 (đã đóng) -> báo lỗi kèm giờ mở lại ngày hôm sau (05:00)
        legs_closed = [
            dict(mode="metro", route_code="M1", from_stop_name="Bến Thành", wait_minutes=3.0, planned_minutes=12.0)
        ]
        err_closed = check_legs(legs_closed, datetime(2026, 12, 14, 22, 5, tzinfo=DEFAULT_TZ))
        self.assertIsNotNone(err_closed)
        self.assertIn("05:00", err_closed)

    # Bug #4: Đồng nhất tọa độ Bến tàu thủy Bình An giữa 2 bộ dữ liệu (< 15 m thay vì 552 m)
    def test_binh_an_coordinates_consistent_across_datasets(self) -> None:
        sample = json.loads((ROOT / "data/sample/do_thi_da_phuong_thuc.json").read_text(encoding="utf-8"))
        pilot = json.loads((ROOT / "data/sample/pilot_bus153_metro1.json").read_text(encoding="utf-8"))
        with (DATA / "stops.csv").open(encoding="utf-8-sig", newline="") as f:
            ferry_stop = next(r for r in csv.DictReader(f) if r["StopId"] == "7683")
        ref_pt = (float(ferry_stop["Lat"]), float(ferry_stop["Lng"]))

        for dataset in (sample, pilot):
            for node in dataset["nodes"]:
                if node["id"] in ("B153_BINH_AN_DI", "B153_BINH_AN_VE"):
                    d = distance((node["lat"], node["lon"]), ref_pt)
                    self.assertLess(d, 15.0, f"{node['id']} lệch {d:.1f}m so với stops.csv")

    # Bug #5: Chuyến sắp tới (planned) xếp đúng thứ tự thời gian dự kiến (14/12 trước 15/12)
    def test_planned_trips_sorted_chronologically(self) -> None:
        user = create_user(self.engine, "u_order", "Order Test", "pass1234")
        # Tạo chuyến 15/12 trước, rồi tạo chuyến 14/12 sau — và ngược lại: 14/12 luôn phải đứng trước 15/12!
        t14 = create_manual_trip(
            self.engine,
            user["id"],
            route_label="Chuyến ngày 14/12",
            origin_name="A",
            dest_name="B",
            status="planned",
            target_arrival_at=datetime(2026, 12, 14, 7, 30, tzinfo=DEFAULT_TZ),
        )
        t15 = create_manual_trip(
            self.engine,
            user["id"],
            route_label="Chuyến ngày 15/12",
            origin_name="A",
            dest_name="B",
            status="planned",
            target_arrival_at=datetime(2026, 12, 15, 7, 30, tzinfo=DEFAULT_TZ),
        )
        t13 = create_manual_trip(
            self.engine,
            user["id"],
            route_label="Chuyến ngày 13/12",
            origin_name="A",
            dest_name="B",
            status="planned",
            target_arrival_at=datetime(2026, 12, 13, 18, 0, tzinfo=DEFAULT_TZ),
        )
        planned = list_trips(self.engine, user["id"], status="planned")
        self.assertEqual([t["id"] for t in planned], [t13["id"], t14["id"], t15["id"]])

    # Bug #7: Chuyến chưa thực hiện (planned) không được nhập tiền thực trả và không cộng vào tổng chi phí
    def test_planned_trip_cannot_record_actual_fare_or_pollute_dashboard(self) -> None:
        user = create_user(self.engine, "u_fare", "Fare Guard", "pass1234")
        with self.assertRaises(ValueError):
            create_manual_trip(
                self.engine,
                user["id"],
                route_label="Chuyến dự kiến",
                origin_name="A",
                dest_name="B",
                status="planned",
                actual_fare_vnd=15000,
            )

        planned = create_manual_trip(
            self.engine,
            user["id"],
            route_label="Chuyến dự kiến hợp lệ",
            origin_name="A",
            dest_name="B",
            status="planned",
            planned_fare_vnd=11000,
        )
        with self.assertRaises(ValueError):
            update_trip(self.engine, user["id"], planned["id"], actual_fare_vnd=11000)

        # Phòng vệ tầng thống kê: ngay cả khi dữ liệu cũ trong DB lỡ có actual_fare_vnd trên dòng planned
        with self.engine.begin() as conn:
            conn.execute(update(trips).where(trips.c.id == planned["id"]).values(actual_fare_vnd=99000))
        metrics = compute_dashboard_metrics(load_user_trips_df(self.engine, user["id"]))
        self.assertEqual(metrics["total_actual_fare_vnd"], 0)
        self.assertEqual(metrics["fare_recorded_count"], 0)

    # Hiệu năng SQL: sửa lỗi N+1 trong list_trips (15 chuyến chỉ mất tối đa 2 truy vấn SQL)
    def test_list_trips_eliminates_n_plus_one_queries(self) -> None:
        seed_demo_data(self.engine)
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None

        sql_count = 0

        def _count_queries(_conn, _cursor, _statement, _parameters, _context, _executemany):
            nonlocal sql_count
            sql_count += 1

        event.listen(self.engine, "before_cursor_execute", _count_queries)
        try:
            items = list_trips(self.engine, huy["id"], include_legs=True)
        finally:
            event.remove(self.engine, "before_cursor_execute", _count_queries)

        self.assertGreaterEqual(len(items), 11)
        self.assertLessEqual(sql_count, 2, f"Phát hiện N+1 SQL: đã chạy {sql_count} truy vấn cho {len(items)} chuyến")

    # Biểu đồ giờ xuất bến (departures.csv) và giá vé thành phố (route_info.csv)
    def test_departures_timetable_and_city_fares(self) -> None:
        # Tuyến 04 (route_id=4, Outbound=True -> TimeTableOut, 05:30 - 20:30)
        board_dt, wait_min, tomorrow_dt = next_departure_for_stop(
            "4", True, 10.0, datetime(2026, 12, 14, 8, 0, tzinfo=DEFAULT_TZ)
        )
        self.assertIsNotNone(board_dt)
        self.assertIsNotNone(wait_min)
        self.assertIsNone(tomorrow_dt)
        self.assertGreaterEqual(wait_min, 0.0)
        self.assertLessEqual(wait_min, 40.0)

        # Sau 23:00 -> hết chuyến hôm nay, trả về chuyến đầu ngày mai
        board_late, _, tomorrow_first = next_departure_for_stop(
            "4", True, 10.0, datetime(2026, 12, 14, 23, 0, tzinfo=DEFAULT_TZ)
        )
        self.assertIsNone(board_late)
        self.assertIsNotNone(tomorrow_first)
        self.assertEqual(tomorrow_first.date().day, 15)

        # Giá vé thành phố từ route_info.csv và Metro 1 từ metro_fares.json
        self.assertEqual(route_fare_vnd("04", route_id="4"), 6000)
        self.assertEqual(route_fare_vnd("01", route_id="1"), 5000)
        self.assertEqual(route_fare_vnd("M1", payment_method="cashless", origin_stop="M1-01", dest_stop="M1-14"), 19000)
        self.assertEqual(route_fare_vnd("M1", payment_method="cash", origin_stop="M1-01", dest_stop="M1-14"), 20000)

    # Địa điểm yêu thích, lịch sử tìm kiếm, Đi lại chuyến này, Dashboard mở rộng & ML dự đoán
    def test_places_history_clone_extended_dashboard_and_ml_predict(self) -> None:
        seed_demo_data(self.engine)
        huy = authenticate_user(self.engine, "huy", "huy123")
        hoang = authenticate_user(self.engine, "hoang", "hoang123")
        assert huy is not None and hoang is not None

        # Favorite places + user isolation + chronological order (trước tới sau)
        p1 = save_favorite_place(self.engine, huy["id"], "Công ty", "Quận 1", category="work")
        save_favorite_place(self.engine, huy["id"], "Nhà", "Bến tàu thủy Bình An", category="home")
        save_favorite_place(self.engine, huy["id"], "Trường", "280 An Dương Vương, Quận 5", category="school")
        favs = list_favorite_places(self.engine, huy["id"])
        self.assertEqual([f["label"] for f in favs], ["Công ty", "Nhà", "Trường"])
        self.assertEqual(len(list_favorite_places(self.engine, hoang["id"])), 0)
        with self.assertRaises(PermissionError):
            delete_favorite_place(self.engine, hoang["id"], p1["id"])
        self.assertTrue(delete_favorite_place(self.engine, huy["id"], p1["id"]))

        # Search history deduplication & ordering
        record_search_history(self.engine, huy["id"], "Quận 5", "Bến Thành")
        record_search_history(self.engine, huy["id"], "Thảo Điền", "Suối Tiên")
        record_search_history(self.engine, huy["id"], "Quận 5", "Bến Thành")
        hist = list_search_history(self.engine, huy["id"], limit=5)
        self.assertEqual(len(hist), 2)
        self.assertEqual(hist[0]["origin_query"], "Quận 5")

        # Đi lại chuyến này (clone)
        huy_trips = list_trips(self.engine, huy["id"], status="completed", limit=1)
        cloned = clone_trip_as_planned(self.engine, huy["id"], huy_trips[0]["id"])
        self.assertEqual(cloned["status"], "planned")
        self.assertEqual(cloned["route_label"], huy_trips[0]["route_label"])
        self.assertEqual(len(cloned["legs"]), len(huy_trips[0]["legs"]))

        # Dashboard mở rộng + ML predict_trip_duration
        df_huy = load_user_trips_df(self.engine, huy["id"])
        metrics = compute_dashboard_metrics(df_huy)
        self.assertIsNotNone(metrics["avg_daily_fare_vnd"])
        self.assertGreater(metrics["current_month_minutes"], 0)
        self.assertIsNotNone(metrics["on_time_rate_pct"])
        self.assertIsNotNone(metrics["best_time_window"])
        self.assertIsNotNone(metrics["month_comparison"])

        pred = predict_trip_duration(
            df_huy,
            huy_trips[0]["route_signature"],
            datetime(2026, 12, 14, 6, 55, tzinfo=DEFAULT_TZ),
        )
        self.assertTrue(pred["ready"])
        self.assertGreater(pred["predicted_minutes"], 15.0)
        self.assertEqual(pred["recent_total"], 10)
        self.assertGreaterEqual(pred["recent_late_count"], 1)

    # Lỗi 1 (vòng 2): 239/239 biến thể tuyến có departures.csv phải bị chặn khi đến sau chuyến cuối 5 phút
    def test_all_239_timetable_variants_rejected_5min_after_last_departure(self) -> None:
        dep_idx = _departures_index()
        day_base = datetime(2026, 12, 14, 0, 0, tzinfo=DEFAULT_TZ)

        # Kiểm tra đích danh tuyến 01 lúc 20:35 (chuyến cuối 20:30) và 20:28 (vẫn kịp chuyến 20:30)
        leg_01_late = [
            dict(
                mode="bus",
                route_code="01",
                bus_ref="01",
                route_id="1",
                outbound=True,
                stop_elapsed_minutes=0.0,
                from_stop_name="Công trường Mê Linh",
                wait_minutes=7.0,
                planned_minutes=20.0,
                travel_minutes=13.0,
            )
        ]
        err_01 = check_legs(leg_01_late, datetime(2026, 12, 14, 20, 35, tzinfo=DEFAULT_TZ))
        self.assertIsNotNone(err_01)
        self.assertIn("05:00", err_01)

        leg_01_ok = [dict(leg_01_late[0])]
        err_01_ok = check_legs(leg_01_ok, datetime(2026, 12, 14, 20, 28, tzinfo=DEFAULT_TZ))
        self.assertIsNone(err_01_ok)
        self.assertEqual(leg_01_ok[0]["board_at"].strftime("%H:%M"), "20:30")

        # Quét toàn bộ biến thể trong variants.csv có dữ liệu departures.csv
        checked = 0
        passed_wrongly = 0
        with (DATA / "variants.csv").open(encoding="utf-8-sig", newline="") as f:
            for v in csv.DictReader(f):
                rid = str(v["RouteId"]).strip()
                outbound = str(v["Outbound"]).strip().lower() == "true"
                direction = "TimeTableOut" if outbound else "TimeTableIn"
                secs = dep_idx.get((rid, direction))
                if not secs:
                    continue
                checked += 1
                last_sec = max(secs)
                late_dt = day_base + timedelta(seconds=last_sec + 300)  # sau chuyến cuối 5 phút
                leg = dict(
                    mode="bus",
                    route_code=v["RouteNo"],
                    bus_ref=v["RouteNo"],
                    route_id=rid,
                    outbound=outbound,
                    stop_elapsed_minutes=0.0,
                    from_stop_name=v["StartStop"],
                    wait_minutes=7.0,
                    planned_minutes=20.0,
                    travel_minutes=13.0,
                )
                if check_legs([leg], late_dt) is None:
                    passed_wrongly += 1

        self.assertGreaterEqual(checked, 239)
        self.assertEqual(passed_wrongly, 0, f"Vẫn có {passed_wrongly}/{checked} biến thể vượt qua kiểm tra sau chuyến cuối 5 phút")

    # Lỗi 2 (vòng 2): Đến trước 22:05 từ Ga Bến Thành đến Ga Bến xe Suối Tiên phải tìm được chuyến Metro
    def test_backwards_arrive_before_2205_ben_thanh_to_suoi_tien(self) -> None:
        points, names, *_ = network()
        origin = (names["M1-01"], points["M1-01"])
        dest = (names["M1-14"], points["M1-14"])
        moment = datetime(2026, 12, 14, 22, 5, tzinfo=DEFAULT_TZ)

        starts = nearby(origin[1], moment, online=False, by_date=True)
        ends = nearby(dest[1], moment, reverse=True, online=False, by_date=True)
        self.assertTrue(starts)
        self.assertTrue(ends)

        opts, err = plan_options(origin, dest, starts, ends, moment, backwards=True, online=False)
        self.assertIsNone(err)
        self.assertGreaterEqual(len(opts), 1)
        opt = opts[0]
        metro_legs = [l for l in opt["legs"] if l["mode"] == "metro"]
        self.assertTrue(metro_legs)
        self.assertLessEqual(metro_legs[0]["board_at"], datetime(2026, 12, 14, 22, 0, tzinfo=DEFAULT_TZ))
        self.assertLess(abs(opt["legs"][-1]["end_at"] - moment), timedelta(seconds=1))

    # Lỗi 3 (vòng 2): Ban đêm 00:10, 2 điểm cách 600 m vẫn tìm được đường đi bộ
    def test_night_walking_600m_at_0010_supported(self) -> None:
        a = ("Điểm A", (10.77060, 106.69738))
        b = ("Điểm B (cách ~600m)", (10.77600, 106.69738))
        d = distance(a[1], b[1])
        self.assertGreater(d, 550)
        self.assertLess(d, 650)

        moment = datetime(2026, 12, 14, 0, 10, tzinfo=DEFAULT_TZ)
        opts, err = plan_options(a, b, [], [], moment, backwards=False, online=False)
        self.assertIsNone(err)
        self.assertEqual(len(opts), 1)
        self.assertTrue(opts[0]["is_direct_walk"])
        self.assertEqual(opts[0]["fare_vnd"], 0)
        self.assertGreater(opts[0]["minutes"], 5.0)

    # Lỗi 4 (vòng 2): Đi lại chuyến này phải tính target_arrival_at = now + planned_minutes, không tính trễ oan
    def test_clone_trip_sets_future_target_arrival_and_preserves_on_time_rate(self) -> None:
        user = create_user(self.engine, "u_clone", "Clone Test", "pass1234")
        t_orig = create_manual_trip(
            self.engine,
            user["id"],
            route_label="Nhà → Trường",
            origin_name="Bình An",
            dest_name="Bến Thành",
            status="completed",
            planned_minutes=33.66,
            actual_minutes=34.0,
            started_at=datetime(2026, 12, 10, 6, 55, tzinfo=DEFAULT_TZ),
            ended_at=datetime(2026, 12, 10, 7, 29, tzinfo=DEFAULT_TZ),
        )
        cloned = clone_trip_as_planned(self.engine, user["id"], t_orig["id"])
        self.assertIsNotNone(cloned["target_arrival_at"])
        self.assertIsNotNone(cloned["recommended_departure_at"])
        diff_min = (cloned["target_arrival_at"] - cloned["recommended_departure_at"]).total_seconds() / 60.0
        self.assertAlmostEqual(diff_min, 33.66, places=1)

        # Bắt đầu và đi thử trong 1 phút -> phải được tính là ĐÚNG GIỜ (100%), không bị tính trễ!
        t0 = cloned["recommended_departure_at"]
        start_trip(self.engine, user["id"], cloned["id"], started_at=t0)
        complete_trip(self.engine, user["id"], cloned["id"], ended_at=t0 + timedelta(minutes=1))
        metrics = compute_dashboard_metrics(load_user_trips_df(self.engine, user["id"]))
        self.assertEqual(metrics["on_time_rate_pct"], 100.0)

    # Lỗi 5 & 6 (vòng 2): Icon chỉ dẫn đi bộ BusMap và tách chuyến dự kiến đã quá hạn khỏi Sắp tới
    def test_walk_icons_and_overdue_planned_trip_separation(self) -> None:
        self.assertEqual(_walk_step_icon("Rẽ phải theo Nguyễn Văn Cừ · 100 m"), "→")
        self.assertEqual(_walk_step_icon("Rẽ trái theo An Dương Vương · 150 m"), "←")
        self.assertEqual(_walk_step_icon("Đi thẳng theo Trần Hưng Đạo · 200 m"), "↑")
        self.assertEqual(_walk_step_icon("Đến điểm cuối chặng đi bộ."), "📍")

        user = create_user(self.engine, "u_overdue", "Overdue Test", "pass1234")
        ref_now = datetime(2026, 12, 13, 22, 30, tzinfo=DEFAULT_TZ)
        t_old = create_manual_trip(
            self.engine,
            user["id"],
            route_label="Chuyến quá hạn 10/12",
            origin_name="A",
            dest_name="B",
            status="planned",
            target_arrival_at=datetime(2026, 12, 10, 7, 30, tzinfo=DEFAULT_TZ),
        )
        t_future = create_manual_trip(
            self.engine,
            user["id"],
            route_label="Chuyến sắp tới 14/12",
            origin_name="A",
            dest_name="B",
            status="planned",
            target_arrival_at=datetime(2026, 12, 14, 7, 30, tzinfo=DEFAULT_TZ),
        )
        planned = list_trips(self.engine, user["id"], status="planned")
        self.assertTrue(is_planned_trip_overdue(t_old, reference_dt=ref_now))
        self.assertFalse(is_planned_trip_overdue(t_future, reference_dt=ref_now))
        upcoming, overdue = split_planned_trips(planned, reference_dt=ref_now)
        self.assertEqual([t["id"] for t in upcoming], [t_future["id"]])
        self.assertEqual([t["id"] for t in overdue], [t_old["id"]])

    # Hệ thống Theme Đa Thế Hệ (Urban Eco-Wayfinding): kiểm chứng toán học WCAG 2.2 AA/AAA & Mã hóa 3 lớp
    def test_urban_eco_wayfinding_wcag_contrast_and_triple_encoding(self) -> None:
        def _rel_lum(hex_color: str) -> float:
            h = hex_color.lstrip("#")
            rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
            lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
            return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

        def _contrast(c1: str, c2: str) -> float:
            l1, l2 = _rel_lum(c1), _rel_lum(c2)
            hi, lo = max(l1, l2), min(l1, l2)
            return (hi + 0.05) / (lo + 0.05)

        for mode_key in ("daylightStandard", "nightCommuteDark", "easyViewHighContrast"):
            tk = get_tokens(mode_key)
            c = tk["colors"]
            # Chữ chính, chữ phụ, Dải chỉ dẫn vượt chuẩn AAA (>= 7.0:1); màu thương hiệu Đồng Xanh #1B6B3A đạt 6.54:1 (AA & AAA Large)
            self.assertGreaterEqual(_contrast(c["textPrimary"], c["bgSurface"]), 7.0, mode_key)
            self.assertGreaterEqual(_contrast(c["textSecondary"], c["bgSurface"]), 7.0, mode_key)
            self.assertGreaterEqual(_contrast(c["brandPrimary"], c["brandOnPrimary"]), 6.5, mode_key)
            self.assertGreaterEqual(_contrast(c["accentWayfinding"], c["accentOnWayfinding"]), 7.0, mode_key)
            # Chữ chú thích và viền giao diện vượt chuẩn AA (>= 4.5:1)
            self.assertGreaterEqual(_contrast(c["textMuted"], c["bgSurface"]), 4.5, mode_key)
            self.assertGreaterEqual(_contrast(c["borderDefault"], c["bgSurface"]), 3.0, mode_key)
            # Plotly layout đồng bộ theo từng mode
            pl = plotly_theme_layout(mode_key)
            self.assertEqual(pl["paper_bgcolor"], c["bgSurface"])
            # Dải Vàng Chỉ Dẫn & mã hóa 3 lớp hoạt động
            wf = wayfinding_strip_html("⚡", "Bước tiếp theo", "Ra trạm", mode_key)
            self.assertIn(c["accentWayfinding"], wf)

        # Kiểm tra Mã hóa 3 lớp: Buýt điện (E) vs Buýt thường (B) vs Metro (M) vs Đi bộ
        self.assertTrue(is_electric_bus("153_DI"))
        self.assertFalse(is_electric_bus("01"))
        self.assertEqual(transit_style("bus", "153_DI", "daylightStandard")["prefix"], "E")
        self.assertEqual(transit_style("bus", "01", "daylightStandard")["prefix"], "B")
        self.assertEqual(transit_style("metro", "M1", "daylightStandard")["prefix"], "M")
        badge = transit_badge_html("bus", "153_DI", theme_mode="easyViewHighContrast")
        self.assertIn("#004D38", badge)
        self.assertIn(">E<", badge)
        self.assertEqual(get_tokens("easyViewHighContrast")["ergo"]["touchTargetMin"], "60px")
        self.assertEqual(DESIGN_TOKENS["themeName"], "Urban Eco-Wayfinding (VN Transit)")

    def test_ml_coaching_card_respects_include_demo_samples(self) -> None:
        seed_demo_data(self.engine)
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None
        target_dt = datetime(2026, 12, 14, 7, 30, tzinfo=DEFAULT_TZ)
        advice = {
            "recommended_departure_at": datetime(2026, 12, 14, 6, 56, tzinfo=DEFAULT_TZ),
            "recommended_departure_str": "06:56",
            "chosen_minutes": 34.0,
            "travel_mode": "normal",
            "metric_name": "Trung vị (P50)",
            "buffer_minutes": 0.0,
            "includes_demo_samples": True,
        }
        rendered_html: list[str] = []
        with patch("src.ui.itinerary.st.markdown", side_effect=lambda body, **_kw: rendered_html.append(body)):
            # Khi tính cả dữ liệu mẫu (12 chuyến demo) -> hiển thị dòng Ridge và số chuyến gần nhất
            render_ml_coaching_card(
                self.engine, huy["id"], advice, target_dt, "B153_BINH_AN_DI->M1-01|153_DI+M1", include_demo_samples=True
            )
            self.assertIn("Ridge", rendered_html[-1])

            # Khi tắt dữ liệu mẫu -> user huy chưa có chuyến 'real' hoàn tất -> không dùng demo_sample
            render_ml_coaching_card(
                self.engine, huy["id"], advice, target_dt, "B153_BINH_AN_DI->M1-01|153_DI+M1", include_demo_samples=False
            )
            self.assertNotIn("Ridge", rendered_html[-1])
            self.assertNotIn("đến trễ", rendered_html[-1])

    def test_direct_walk_and_address_trip_persist_and_restore_map(self) -> None:
        user = create_user(self.engine, "u_walkmap", "Walk Map", "pass1234")
        a = ("Điểm đi tự do", (10.77060, 106.69738))
        b = ("Điểm đến tự do", (10.77260, 106.69838))
        moment = datetime(2026, 12, 14, 8, 30, tzinfo=DEFAULT_TZ)
        opts, err = plan_options(a, b, [], [], moment, backwards=False, online=False)
        self.assertIsNone(err)
        self.assertTrue(opts[0]["is_direct_walk"])

        saved = create_planned_trip(
            self.engine,
            user["id"],
            opts[0],
            None,
            a[0],
            None,
            b[0],
            target_arrival_at=opts[0]["legs"][-1]["end_at"],
            recommended_departure_at=opts[0]["departure"],
            deduplicate=True,
        )
        self.assertEqual(len(saved["legs"]), 1)
        self.assertIsNotNone(_parse_geo_code(saved["legs"][0]["from_stop_code"]))
        self.assertIsNotNone(_parse_geo_code(saved["legs"][0]["to_stop_code"]))

        restored = _build_trip_map_option(self.engine, saved)
        self.assertIsNotNone(restored)
        m_opt, m_stops = restored
        self.assertEqual(len(m_opt["legs"]), 1)
        self.assertEqual(len(m_opt["legs"][0]["coordinates"]), 2)
        fmap = build_route_map(m_opt, m_stops)
        self.assertIn("Điểm đi tự do", fmap.get_root().render())

        # Nhân bản chuyến đi bộ -> vẫn giữ nguyên tọa độ GEO để vẽ bản đồ
        cloned = clone_trip_as_planned(self.engine, user["id"], saved["id"])
        restored_clone = _build_trip_map_option(self.engine, cloned)
        self.assertIsNotNone(restored_clone)
        self.assertEqual(len(restored_clone[0]["legs"]), 1)

    def test_session_token_valid_for_30_days_and_rejects_expired_or_tampered(self) -> None:
        u = create_user(self.engine, "u_persist", "Persist User", "pass1234")
        t0 = 1_700_000_000
        tok = create_session_token(self.engine, u["id"], now_ts=t0)
        self.assertIsNotNone(tok)

        # Sau 29 ngày vẫn hợp lệ
        ok_user = verify_session_token(self.engine, tok, now_ts=t0 + 29 * 86400)
        self.assertIsNotNone(ok_user)
        self.assertEqual(ok_user["username"], "u_persist")

        # Sau 30 ngày + 1 giây phải hết hạn
        self.assertIsNone(verify_session_token(self.engine, tok, now_ts=t0 + 30 * 86400 + 1))

        # Sửa chữ ký hoặc giả mạo payload phải bị từ chối
        parts = tok.split(".")
        self.assertIsNone(verify_session_token(self.engine, f"{int(parts[0]) + 1}.{parts[1]}.{parts[2]}", now_ts=t0 + 10))
        self.assertIsNone(verify_session_token(self.engine, f"{parts[0]}.{parts[1]}.deadbeef", now_ts=t0 + 10))

    def test_offline_places_metro_landmarks_word_boundary_and_cancel_active_trip(self) -> None:
        # 14 ga Metro 1 và địa danh phổ biến phải tìm được khi offline
        res_bt, _ = places("Bến Thành", online=False)
        self.assertTrue(any("Ga Metro Bến Thành" in lbl for lbl, _ in res_bt))
        res_cho, _ = places("Chợ Bến Thành", online=False)
        self.assertTrue(any("Chợ Bến Thành" in lbl for lbl, _ in res_cho))

        # 'An Phú' không được khớp nhầm sang 'Tân Phú' ở vị trí đầu
        res_ap, _ = places("An Phú", online=False)
        self.assertTrue(res_ap)
        self.assertIn("An Phú", res_ap[0][0])
        self.assertNotIn("Tân Phú", res_ap[0][0])

        # describe_point trả về mô tả dễ hiểu thay vì tọa độ thô
        desc = describe_point(10.7706, 106.69738)
        self.assertIn("Bến Thành", desc)

        # Hủy chuyến đang đi xóa luôn chuyến đó (không giữ lại ở mục Dự kiến)
        u = create_user(self.engine, "u_cancel", "Cancel User", "pass1234")
        planned = create_manual_trip(
            self.engine, u["id"], route_label="A → B", origin_name="A", dest_name="B", status="planned"
        )
        started, _ = start_trip(self.engine, u["id"], planned["id"])
        self.assertEqual(started["status"], "in_progress")
        cancelled = cancel_active_trip(self.engine, u["id"], planned["id"])
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertIsNone(get_trip(self.engine, u["id"], planned["id"]))
        self.assertEqual(list_trips(self.engine, u["id"], status="all"), [])


if __name__ == "__main__":
    unittest.main()
