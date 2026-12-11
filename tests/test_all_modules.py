"""M12: Bộ kiểm thử tích hợp toàn diện cho các module M01–M12 (chạy: python -m unittest discover -s tests -v)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from scripts.setup_demo import seed_demo_data
from src.data_catalog import audit_dataset
from src.db import DEFAULT_TZ, fares, get_engine, init_db, now_vn, route_edges, routes, stops, trip_legs
from src.etl import load_snapshot_to_db
from src.services.auth import authenticate_user, create_user, ensure_demo_users
from src.services.dashboard_stats import (
    compute_dashboard_metrics,
    list_user_route_codes,
    load_user_trips_df,
)
from src.services.departure_advisor import advise_departure_from_db, compute_departure_advice_from_df
from src.services.ml_predictor import evaluate_duration_regression
from src.services.osm_network import load_osm_routes, match_leg_geometry
from src.services.route_planner import compare_route_options, lookup_route_stop_sequence
from src.services.trip_manager import (
    complete_trip,
    create_manual_trip,
    create_planned_trip,
    delete_trip,
    format_fare_display,
    get_active_trip,
    get_trip,
    list_saved_routes,
    list_trips,
    save_favorite_route,
    start_trip,
    update_trip,
)
from src.ui.explain_chart import build_departure_explanation_figure
from src.ui.map_view import build_route_map


class AllModulesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = get_engine("sqlite:///:memory:")
        init_db(self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()

    # --- M01 ---
    def test_m01_catalog_and_scope_audit(self) -> None:
        report = audit_dataset()
        self.assertTrue(report["schema_alignment_ready"])
        self.assertEqual(report["validation_issues"], [])
        inv = report["demo_inventory"]
        self.assertEqual(inv["metro_stations_count"], 14)
        self.assertEqual(inv["bus_stop_order_rows"], 178)
        self.assertEqual(inv["bus_route_direction_combos"], 6)
        self.assertEqual(inv["multimodal_nodes_count"], 36)
        self.assertEqual(inv["multimodal_edges_total"], 67)
        self.assertEqual(inv["metro_fare_pairs"]["cash"], 196)
        self.assertEqual(inv["metro_fare_pairs"]["cashless"], 196)

    # --- M02 ---
    def test_m02_schema_constraints_and_timezone(self) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                routes.insert().values(
                    route_code="M1", route_name="Metro 1", mode="metro", is_routable=True
                )
            )
            with self.assertRaises(IntegrityError):
                conn.execute(
                    routes.insert().values(
                        route_code="M1", route_name="Dup", mode="metro", is_routable=True
                    )
                )

        with self.engine.begin() as conn:
            with self.assertRaises(IntegrityError):
                conn.execute(
                    route_edges.insert().values(
                        edge_key="bad_fk",
                        from_stop_code="NON_EXISTENT_A",
                        to_stop_code="NON_EXISTENT_B",
                        mode="walk",
                        minutes=1.0,
                    )
                )

        ts = now_vn()
        self.assertIsNotNone(ts.tzinfo)
        self.assertEqual(ts.utcoffset(), timedelta(hours=7))

    # --- M03 ---
    def test_m03_etl_counts_and_idempotency(self) -> None:
        r1 = load_snapshot_to_db(self.engine)
        r2 = load_snapshot_to_db(self.engine)
        self.assertEqual(r1["error_count"], 0)
        self.assertEqual(r1["counts"], r2["counts"])
        self.assertEqual(r1["counts"]["metro_stops"], 14)
        self.assertEqual(r1["counts"]["bus_route_stops"], 178)
        self.assertEqual(r1["counts"]["route_edges_total"], 67)
        self.assertEqual(r1["counts"]["metro_fares_total"], 392)

        bus_rows = lookup_route_stop_sequence(self.engine, route_code="153")
        self.assertEqual(len(bus_rows), 66)  # 34 + 32

    # --- M04 ---
    def test_m04_multimodal_routing_merge_labels_and_edge_cases(self) -> None:
        load_snapshot_to_db(self.engine)

        # Ca đối chiếu đa phương thức
        res = compare_route_options(self.engine, "B154_BINH_KHANH", "B156V_GA_HOA_HUNG")
        self.assertIsNone(res["error"])
        self.assertGreaterEqual(len(res["options"]), 1)
        opt = res["options"][0]
        self.assertAlmostEqual(opt["minutes"], 52.16, places=2)
        self.assertEqual(opt["fare_vnd"], 17000)
        self.assertEqual(opt["transfers"], 2)
        self.assertIn("Nhanh nhất", opt["labels"])
        self.assertGreaterEqual(len(opt["legs"]), 3)

        # Ca thanh toán tiền mặt tăng 1.000đ cho Metro
        res_cash = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01", payment_method="cash")
        res_cashless = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01", payment_method="cashless")
        self.assertEqual(res_cash["options"][0]["fare_vnd"] - res_cashless["options"][0]["fare_vnd"], 1000)

        # Ca không có đường nối
        with self.engine.begin() as conn:
            conn.execute(
                stops.insert().values(
                    stop_code="ISOLATED_X",
                    stop_name="Trạm cô lập",
                    mode="bus",
                    lat=10.77,
                    lon=106.70,
                    is_routable=True,
                )
            )
        no_path = compare_route_options(self.engine, "ISOLATED_X", "M1-01")
        self.assertIsNotNone(no_path["error"])
        self.assertEqual(no_path["options"], [])

        # Ca thiếu bảng vé: báo rõ warning nhưng vẫn tìm được đường theo thời gian/chuyển tuyến
        with self.engine.begin() as conn:
            conn.execute(fares.delete().where(fares.c.route_code == "153_DI"))
        no_fare = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01")
        self.assertTrue(any("bảng vé" in w.lower() for w in no_fare["warnings"]))
        self.assertGreaterEqual(len(no_fare["options"]), 1)

    # --- M05 Map build ---
    def test_m05_folium_map_rendering(self) -> None:
        load_snapshot_to_db(self.engine)
        res = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01")
        fmap = build_route_map(res["options"][0])
        html = fmap.get_root().render()
        self.assertIn("OpenStreetMap", html)
        self.assertIn("Bến Thành", html)

    # --- M06 & M07 ---
    def test_m06_m07_auth_isolation_lifecycle_double_click_and_cascade(self) -> None:
        load_snapshot_to_db(self.engine)
        ensure_demo_users(self.engine)
        huy = authenticate_user(self.engine, "huy", "huy123")
        hoang = authenticate_user(self.engine, "hoang", "hoang123")
        self.assertIsNotNone(huy)
        self.assertIsNotNone(hoang)
        self.assertIsNone(authenticate_user(self.engine, "huy", "sai_mat_khau"))

        # Kiểm tra lưu hành trình quen thuộc cô lập theo user
        sr = save_favorite_route(self.engine, huy["id"], "Nhà → Trường", "B153_BINH_AN_DI", "M1-01")
        self.assertEqual(len(list_saved_routes(self.engine, huy["id"])), 1)
        self.assertEqual(len(list_saved_routes(self.engine, hoang["id"])), 0)

        plan = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01")
        trip = create_planned_trip(
            self.engine,
            huy["id"],
            plan["options"][0],
            "B153_BINH_AN_DI",
            plan["start_name"],
            "M1-01",
            plan["goal_name"],
            saved_route_id=sr["id"],
        )
        self.assertEqual(trip["status"], "planned")
        self.assertIsNone(trip["actual_fare_vnd"])
        self.assertEqual(len(trip["legs"]), 3)

        # Hoàng không được đọc, sửa, bắt đầu hoặc xóa chuyến của Huy
        with self.assertRaises(PermissionError):
            get_trip(self.engine, hoang["id"], trip["id"])
        with self.assertRaises(PermissionError):
            start_trip(self.engine, hoang["id"], trip["id"])
        with self.assertRaises(PermissionError):
            update_trip(self.engine, hoang["id"], trip["id"], notes="Hack")
        with self.assertRaises(PermissionError):
            delete_trip(self.engine, hoang["id"], trip["id"])

        # Bắt đầu chuyến + kiểm tra bấm lặp
        t0 = datetime(2026, 11, 20, 6, 56, tzinfo=DEFAULT_TZ)
        t_run, changed1 = start_trip(self.engine, huy["id"], trip["id"], started_at=t0)
        self.assertTrue(changed1)
        t_run2, changed2 = start_trip(self.engine, huy["id"], trip["id"], started_at=t0 + timedelta(minutes=10))
        self.assertFalse(changed2)
        self.assertEqual(t_run["started_at"], t_run2["started_at"])

        # Đăng nhập lại vẫn tìm thấy chuyến đang đi
        active = get_active_trip(self.engine, huy["id"])
        self.assertIsNotNone(active)
        self.assertEqual(active["id"], trip["id"])

        # Bấm Đã đến nơi lần 1 và lần 2 (giữ nguyên mốc kết thúc)
        t_done, c1 = complete_trip(
            self.engine,
            huy["id"],
            trip["id"],
            ended_at=t0 + timedelta(minutes=34),
            actual_fare_vnd=0,  # Vé 0 đồng hợp lệ!
        )
        self.assertTrue(c1)
        self.assertEqual(t_done["actual_fare_vnd"], 0)
        self.assertNotEqual(format_fare_display(0), format_fare_display(None))

        t_done2, c2 = complete_trip(
            self.engine,
            huy["id"],
            trip["id"],
            ended_at=t0 + timedelta(minutes=99),
            actual_fare_vnd=50000,
        )
        self.assertFalse(c2)
        self.assertEqual(t_done["ended_at"], t_done2["ended_at"])
        self.assertEqual(t_done["actual_minutes"], t_done2["actual_minutes"])

        # Xóa chuyến xóa luôn các chặng liên quan
        self.assertTrue(delete_trip(self.engine, huy["id"], trip["id"]))
        with self.engine.connect() as conn:
            leg_cnt = conn.execute(select(func.count()).select_from(trip_legs)).scalar_one()
        self.assertEqual(leg_cnt, 0)

    # --- M09 & M10 ---
    def test_m09_m10_departure_advisor_and_plotly_alignment(self) -> None:
        seed_demo_data(self.engine)
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None

        plan = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01")
        sig = plan["options"][0]["route_signature"]

        # Kiểm chứng ví dụ trong Doc: đến 07:30, trung vị 34 phút -> 06:56, P90 45 phút -> 06:45
        target = datetime(2026, 11, 25, 7, 30, tzinfo=DEFAULT_TZ)  # Thứ Tư
        adv_normal = advise_departure_from_db(
            self.engine, huy["id"], target, 33.66, travel_mode="normal", route_signature=sig
        )
        adv_exam = advise_departure_from_db(
            self.engine, huy["id"], target, 33.66, travel_mode="exam", route_signature=sig
        )
        self.assertFalse(adv_normal["used_fallback"])
        self.assertEqual(adv_normal["median_minutes"], 34.0)
        self.assertEqual(adv_normal["recommended_departure_str"], "06:56")
        self.assertFalse(adv_exam["used_fallback"])
        self.assertEqual(adv_exam["p90_minutes"], 45.0)
        self.assertEqual(adv_exam["recommended_departure_str"], "06:45")
        self.assertEqual(adv_exam["buffer_minutes"], 11.0)

        # Kiểm chứng biểu đồ M10 khớp cùng giờ từ M09
        fig = build_departure_explanation_figure(adv_exam)
        self.assertIn("06:45", fig.layout.title.text)
        self.assertIn("n=11", fig.layout.title.text)

        # Hành trình mới (thiếu mẫu) + lùi sang ngày hôm trước (00:10 - 30p = 23:40)
        target_midnight = datetime(2026, 11, 25, 0, 10, tzinfo=DEFAULT_TZ)
        adv_new = advise_departure_from_db(
            self.engine, huy["id"], target_midnight, 30.0, travel_mode="exam", route_signature="NEW->ROUTE"
        )
        self.assertTrue(adv_new["used_fallback"])
        self.assertTrue(adv_new["crossed_previous_day"])
        self.assertEqual(adv_new["recommended_departure_str"], "23:40")
        self.assertEqual(adv_new["sample_count"], 0)

        fig_fallback = build_departure_explanation_figure(adv_new)
        self.assertIn("23:40", fig_fallback.layout.title.text)

    # --- M11 & M12 End-to-End ---
    def test_m11_m12_end_to_end_flow_and_dashboard_updates(self) -> None:
        seed_demo_data(self.engine)
        # Kiểm tra chạy lại seed_demo_data giữ nguyên số bản ghi
        seed2 = seed_demo_data(self.engine)
        self.assertEqual(seed2["seeded_demo_trips"], 0)

        # Tạo tài khoản mới hoàn toàn sạch để test luồng: tìm đường -> lưu -> bắt đầu -> hoàn tất -> thống kê
        sv = create_user(self.engine, "sv_test", "Sinh Viên Test", "pass1234")

        plan = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01")
        opt = plan["options"][0]

        # 1. Lưu chuyến dự kiến -> chưa tính vào completed_count và chưa tính tiền
        t1 = create_planned_trip(
            self.engine, sv["id"], opt, "B153_BINH_AN_DI", plan["start_name"], "M1-01", plan["goal_name"]
        )
        m_planned = compute_dashboard_metrics(load_user_trips_df(self.engine, sv["id"]))
        self.assertEqual(m_planned["total_records"], 1)
        self.assertEqual(m_planned["completed_count"], 0)
        self.assertEqual(m_planned["total_actual_fare_vnd"], 0)
        self.assertEqual(m_planned["fare_missing_count"], 1)

        # 2. Bắt đầu & hoàn tất chuyến với vé 11.000đ
        t0 = datetime(2026, 11, 23, 6, 55, tzinfo=DEFAULT_TZ)
        start_trip(self.engine, sv["id"], t1["id"], started_at=t0)
        complete_trip(self.engine, sv["id"], t1["id"], ended_at=t0 + timedelta(minutes=35), actual_fare_vnd=11000)

        # 3. Thêm 1 chuyến vé 0 đồng (hợp lệ) và 1 chuyến chưa ghi tiền (None)
        t2 = create_manual_trip(
            self.engine,
            sv["id"],
            "Nhà → Trường",
            "Bình An",
            "Bến Thành",
            primary_route_code="153_DI",
            started_at=t0 + timedelta(days=1),
            ended_at=t0 + timedelta(days=1, minutes=30),
            planned_minutes=33.66,
            actual_fare_vnd=0,
        )
        t3 = create_manual_trip(
            self.engine,
            sv["id"],
            "Nhà → Trường",
            "Bình An",
            "Bến Thành",
            primary_route_code="153_DI",
            started_at=t0 + timedelta(days=2),
            ended_at=t0 + timedelta(days=2, minutes=40),
            planned_minutes=33.66,
            actual_fare_vnd=None,
        )

        m_after = compute_dashboard_metrics(load_user_trips_df(self.engine, sv["id"]))
        self.assertEqual(m_after["completed_count"], 3)
        self.assertEqual(m_after["total_actual_fare_vnd"], 11000)
        self.assertEqual(m_after["fare_recorded_count"], 2)  # 11.000đ và 0đ
        self.assertEqual(m_after["zero_fare_count"], 1)
        self.assertEqual(m_after["fare_missing_count"], 1)
        self.assertAlmostEqual(m_after["median_actual_minutes"], 35.0, places=2)

        # 4. Sửa tiền chuyến t3 -> thống kê cập nhật ngay
        update_trip(self.engine, sv["id"], t3["id"], actual_fare_vnd=12000)
        m_edited = compute_dashboard_metrics(load_user_trips_df(self.engine, sv["id"]))
        self.assertEqual(m_edited["total_actual_fare_vnd"], 23000)
        self.assertEqual(m_edited["fare_missing_count"], 0)

        # 5. Xóa chuyến t2 -> thống kê cập nhật ngay
        delete_trip(self.engine, sv["id"], t2["id"])
        m_deleted = compute_dashboard_metrics(load_user_trips_df(self.engine, sv["id"]))
        self.assertEqual(m_deleted["completed_count"], 2)
        self.assertEqual(m_deleted["zero_fare_count"], 0)

        # 6. Kiểm tra mô hình ML mở rộng trên dữ liệu của Huy (11 chuyến)
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None
        df_huy = load_user_trips_df(self.engine, huy["id"])
        ml_res = evaluate_duration_regression(df_huy)
        self.assertTrue(ml_res["ready"])
        self.assertGreaterEqual(ml_res["mae_ml"], 0.0)

    def test_osm_network_and_leg_geometry_matching(self) -> None:
        load_snapshot_to_db(self.engine)
        metro_osm = load_osm_routes("metro")
        bus_osm = load_osm_routes("bus")
        self.assertGreaterEqual(len(metro_osm), 2)
        self.assertGreater(len(bus_osm), 300)

        plan = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01")
        self.assertIn("stop_map", plan)
        legs = plan["options"][0]["legs"]
        metro_legs = [leg for leg in legs if leg["mode"] == "metro"]
        walk_legs = [leg for leg in legs if leg["mode"] == "walk"]
        self.assertTrue(metro_legs)
        self.assertTrue(walk_legs)

        metro_shape = match_leg_geometry(metro_legs[0])
        self.assertIsNotNone(metro_shape)
        self.assertGreaterEqual(len(metro_shape), 2)
        self.assertIsNone(match_leg_geometry(walk_legs[0]))

    def test_manual_trip_advisor_merge_dedup_and_dashboard_leg_filters(self) -> None:
        seed_demo_data(self.engine)
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None

        plan = compare_route_options(self.engine, "B153_BINH_AN_DI", "M1-01")
        opt = plan["options"][0]
        target = datetime(2026, 11, 25, 7, 30, tzinfo=DEFAULT_TZ)

        # 1. Chuyến thủ công cùng cặp trạm & tuyến thành phần được ghép chung vào n
        create_manual_trip(
            self.engine,
            huy["id"],
            route_label="Nhà → Trường (thủ công)",
            origin_name=plan["start_name"],
            dest_name=plan["goal_name"],
            origin_stop_code="B153_BINH_AN_DI",
            dest_stop_code="M1-01",
            primary_route_code="153_DI",
            status="completed",
            day_type="weekday",
            started_at=datetime(2026, 11, 24, 6, 55, tzinfo=DEFAULT_TZ),
            ended_at=datetime(2026, 11, 24, 7, 29, tzinfo=DEFAULT_TZ),
            actual_minutes=34.0,
            actual_fare_vnd=11000,
        )
        adv = advise_departure_from_db(
            self.engine,
            huy["id"],
            target,
            opt["minutes"],
            travel_mode="normal",
            route_signature=opt["route_signature"],
            origin_stop_code="B153_BINH_AN_DI",
            dest_stop_code="M1-01",
        )
        self.assertEqual(adv["sample_count"], 12)

        # 2. Lưu chuyến dự kiến có deduplicate=True chống bấm lặp
        first_planned = create_planned_trip(
            self.engine,
            huy["id"],
            opt,
            "B153_BINH_AN_DI",
            plan["start_name"],
            "M1-01",
            plan["goal_name"],
            target_arrival_at=target,
            deduplicate=True,
        )
        second_planned = create_planned_trip(
            self.engine,
            huy["id"],
            opt,
            "B153_BINH_AN_DI",
            plan["start_name"],
            "M1-01",
            plan["goal_name"],
            target_arrival_at=target,
            deduplicate=True,
        )
        self.assertFalse(first_planned["already_existed"])
        self.assertTrue(second_planned["already_existed"])
        self.assertEqual(first_planned["id"], second_planned["id"])

        # 3. Chuyến thủ công trạng thái planned -> start -> complete
        manual_plan = create_manual_trip(
            self.engine,
            huy["id"],
            route_label="Thủ công dự kiến",
            origin_name="Bình An",
            dest_name="Bến Thành",
            primary_route_code="153_DI",
            status="planned",
            target_arrival_at=target,
        )
        self.assertEqual(manual_plan["status"], "planned")
        t_started, c1 = start_trip(self.engine, huy["id"], manual_plan["id"])
        self.assertTrue(c1)
        self.assertEqual(t_started["status"], "in_progress")

        # 4. Dashboard & list_trips lọc được cả mã tuyến ở chặng con (M1)
        df_all = load_user_trips_df(self.engine, huy["id"])
        self.assertIn("M1", list_user_route_codes(df_all))
        df_m1 = load_user_trips_df(self.engine, huy["id"], route_code="M1")
        self.assertEqual(len(df_m1[df_m1["data_source"] == "demo_sample"]), 11)
        listed_m1 = list_trips(self.engine, huy["id"], route_code="M1", include_legs=False, limit=5)
        self.assertEqual(len(listed_m1), 5)

        # 5. Kiểm tra nới lỏng khung giờ khi relax_time_window_if_empty=True
        noon = datetime(2026, 11, 25, 12, 0, tzinfo=DEFAULT_TZ)
        df_huy = load_user_trips_df(self.engine, huy["id"])
        adv_strict = compute_departure_advice_from_df(
            df_huy,
            noon,
            opt["minutes"],
            route_signature=opt["route_signature"],
            origin_stop_code="B153_BINH_AN_DI",
            dest_stop_code="M1-01",
            strict_time_window=True,
            relax_time_window_if_empty=False,
        )
        self.assertEqual(adv_strict["sample_count"], 0)
        self.assertFalse(adv_strict["time_window_relaxed"])

        adv_relaxed = compute_departure_advice_from_df(
            df_huy,
            noon,
            opt["minutes"],
            route_signature=opt["route_signature"],
            origin_stop_code="B153_BINH_AN_DI",
            dest_stop_code="M1-01",
            strict_time_window=True,
            relax_time_window_if_empty=True,
        )
        self.assertEqual(adv_relaxed["sample_count"], 12)
        self.assertTrue(adv_relaxed["time_window_relaxed"])
        self.assertIn("mọi khung giờ", adv_relaxed["basis_label"])

        # 6. advise_departure_from_db truyền được relax_time_window_if_empty và khớp mã tuyến rút gọn "153"
        create_manual_trip(
            self.engine,
            huy["id"],
            route_label="Nhà → Trường (mã tuyến rút gọn)",
            origin_name=plan["start_name"],
            dest_name=plan["goal_name"],
            origin_stop_code="B153_BINH_AN_DI",
            dest_stop_code="M1-01",
            primary_route_code="153",
            status="completed",
            day_type="weekday",
            started_at=datetime(2026, 11, 26, 6, 55, tzinfo=DEFAULT_TZ),
            ended_at=datetime(2026, 11, 26, 7, 29, tzinfo=DEFAULT_TZ),
            actual_minutes=34.0,
            wait_minutes=0.0,
            actual_fare_vnd=11000,
        )
        adv_db_relaxed = advise_departure_from_db(
            self.engine,
            huy["id"],
            noon,
            opt["minutes"],
            route_signature=opt["route_signature"],
            origin_stop_code="B153_BINH_AN_DI",
            dest_stop_code="M1-01",
            relax_time_window_if_empty=True,
        )
        self.assertEqual(adv_db_relaxed["sample_count"], 13)
        self.assertTrue(adv_db_relaxed["time_window_relaxed"])

        # 7. Chặn bắt đầu 2 chuyến in_progress cùng lúc và giữ được wait_minutes = 0.0
        second_planned_trip = create_manual_trip(
            self.engine,
            huy["id"],
            route_label="Chuyến dự kiến thứ 2",
            origin_name="Bình An",
            dest_name="Bến Thành",
            primary_route_code="153_DI",
            status="planned",
            target_arrival_at=target,
        )
        with self.assertRaises(ValueError):
            start_trip(self.engine, huy["id"], second_planned_trip["id"])

        done_zero_wait, changed = complete_trip(
            self.engine,
            huy["id"],
            manual_plan["id"],
            ended_at=datetime(2026, 11, 25, 7, 20, tzinfo=DEFAULT_TZ),
            wait_minutes=0.0,
        )
        self.assertTrue(changed)
        self.assertEqual(done_zero_wait["wait_minutes"], 0.0)


if __name__ == "__main__":
    unittest.main()
