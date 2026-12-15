"""Kiểm thử giao diện Streamlit (AppTest) cho các luồng chính và thành phần mới."""

from __future__ import annotations

import gc
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from scripts.setup_demo import seed_demo_data
from src.db import DEFAULT_TZ, get_engine, now_vn
from src.services.auth import authenticate_user, create_session_token, create_user
from src.services.trip_manager import create_manual_trip, list_saved_routes, list_trips
from src.services.user_places import list_favorite_places, list_search_history
from src.ui.page_my_trips import _build_trip_map_option
from src.ui.page_planner import _default_target_date

ROOT_DIR = Path(__file__).resolve().parent.parent


class AppUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._prev_db_url = os.environ.get("DATABASE_URL")
        cls._tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db_path = (Path(cls._tmp_dir.name) / "ui_test.db").as_posix()
        os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
        st.cache_resource.clear()
        cls.engine = get_engine()
        seed_demo_data(cls.engine)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.engine.dispose()
        try:
            import app as app_module

            app_module._bootstrap_engine().dispose()
        except Exception:
            pass
        st.cache_resource.clear()
        gc.collect()
        if cls._prev_db_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = cls._prev_db_url
        cls._tmp_dir.cleanup()

    def _login(self, username: str, password: str) -> AppTest:
        at = AppTest.from_file(str(ROOT_DIR / "app.py"), default_timeout=20)
        at.run()
        self.assertEqual(len(at.exception), 0, at.exception)
        at.text_input[0].set_value(username)
        at.text_input[1].set_value(password)
        next(b for b in at.button if b.label == "Đăng nhập").click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        return at

    def test_ui_login_logout_clears_session_state(self) -> None:
        at = self._login("huy", "huy123")
        at.session_state["stale_user_key"] = "huy_data"

        logout_btn = [b for b in at.button if b.label == "Đăng xuất"][0]
        logout_btn.click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertNotIn("auth_user_id", at.session_state)
        self.assertNotIn("stale_user_key", at.session_state)

        # Đăng nhập lại bằng tài khoản hoang trên cùng phiên
        at.text_input[0].set_value("hoang")
        at.text_input[1].set_value("hoang123")
        next(b for b in at.button if b.label == "Đăng nhập").click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertTrue(any("hoang" in c.value for c in at.caption))

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 6, 0, tzinfo=DEFAULT_TZ))
    def test_ui_planner_modes_dedup_and_saved_route_guard(self, _now) -> None:
        at = self._login("huy", "huy123")
        at.segmented_control[0].set_value("Ga và trạm quen thuộc")
        at.radio(key="planner_clock").set_value("Đến trước").run()
        self.assertFalse(at.exception, at.exception)
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None

        self.assertTrue(any("06:56" in m.value for m in at.markdown))
        mode_radio = [r for r in at.radio if r.label == "Chế độ gợi ý giờ xuất phát"][0]
        mode_radio.set_value("exam").run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertTrue(any("06:45" in m.value for m in at.markdown))

        # Bấm Lưu chuyến dự kiến 2 lần -> lần 2 báo trùng và không tạo thêm dòng mới
        planned_before = len(list_trips(self.engine, huy["id"], status="planned"))
        save_btn = [b for b in at.button if b.label == "💾 Lưu chuyến dự kiến"][0]
        save_btn.click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertEqual(len(at.success), 1)
        planned_after_first = len(list_trips(self.engine, huy["id"], status="planned"))
        self.assertEqual(planned_after_first, planned_before + 1)

        save_btn = [b for b in at.button if b.label == "💾 Lưu chuyến dự kiến"][0]
        save_btn.click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertTrue(any("đã được lưu trước đó" in info.value for info in at.info))
        self.assertEqual(len(list_trips(self.engine, huy["id"], status="planned")), planned_after_first)

        # Đổi trạm khác với hành trình quen thuộc đang chọn -> saved_route_id phải là None
        fav_box = [s for s in at.selectbox if s.label == "Hành trình quen thuộc"][0]
        fav_keys = [k for k in fav_box.options if "Nhà → Trường" in k]
        self.assertTrue(fav_keys)
        fav_box.set_value(fav_keys[0]).run()
        for key in list(at.session_state.keys()):
            if str(key).startswith("planner_dest_") and str(key) != "planner_dest_custom":
                at.session_state[key] = {"value": "M1-02"}
        at.run()
        save_btn = [b for b in at.button if b.label == "💾 Lưu chuyến dự kiến"][0]
        save_btn.click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        newest_planned = list_trips(self.engine, huy["id"], status="planned", limit=1)[0]
        self.assertEqual(newest_planned["dest_stop_code"], "M1-02")
        self.assertIsNone(newest_planned["saved_route_id"])

    def test_ui_my_trips_manual_planned_flash_and_scroll(self) -> None:
        at = self._login("hoang", "hoang123")
        at.sidebar.radio[0].set_value("my_trips").run()
        self.assertEqual(len(at.exception), 0, at.exception)

        num_inputs_completed = len(at.number_input)
        status_radio = [r for r in at.radio if r.label == "Trạng thái chuyến"][0]
        status_radio.set_value("planned").run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertEqual(num_inputs_completed - len(at.number_input), 2)

        save_manual = [b for b in at.button if b.label == "💾 Lưu chuyến thủ công"][0]
        save_manual.click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertTrue(any("Đã tạo chuyến dự kiến" in s.value for s in at.success))
        self.assertGreaterEqual(len(at.get("iframe")), 1)

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 0, 10, tzinfo=DEFAULT_TZ))
    def test_closed_at_night(self, _now):
        at = self._login("hoang", "hoang123")
        at.segmented_control[0].set_value("Ga và trạm quen thuộc").run()
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(any("ngoài khung" in x.value for x in at.markdown))
        self.assertFalse(any("Lưu chuyến dự kiến" in b.label for b in at.button))

    def _submit_address(
        self,
        at: AppTest,
        start: str,
        end: str = "",
        online: bool = False,
        start_place: dict | None = None,
        end_place: dict | None = None,
        seq: int = 1,
    ) -> None:
        at.session_state["addr_search_box"] = {
            "draft": None,
            "submit": {
                "start": start,
                "end": end,
                "start_place": start_place,
                "end_place": end_place,
                "online": online,
                "seq": seq,
            },
        }
        at.run()

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 8, tzinfo=DEFAULT_TZ))
    def test_address_walk_and_save(self, _now):
        at = self._login("hoang", "hoang123")
        self._submit_address(at, "10.7603, 106.6823", "", online=False, seq=1)
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(any(s.label == "Đi bộ tới" for s in at.selectbox))
        self.assertTrue(any("đường thẳng" in w.value for w in at.warning))

        self._submit_address(at, "10.7603, 106.6823", "10.7706, 106.69738", online=False, seq=2)
        self.assertFalse(at.exception, at.exception)
        self.assertFalse(any(r.label == "So sánh các phương án tối ưu" for r in at.radio))

        # Kiểm tra bấm chọn trực tiếp bằng các thẻ chữ nhật nếu có nhiều hơn 1 phương án
        card_btns = [b for b in at.button if "phút**" in b.label]
        if len(card_btns) > 1:
            card_btns[1].click().run()
            self.assertFalse(at.exception, at.exception)

        next(b for b in at.button if "Lưu chuyến dự kiến" in b.label).click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(at.success)

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 8, tzinfo=DEFAULT_TZ))
    def test_ui_address_real_name_history_and_favorite_picker(self, _now) -> None:
        at = self._login("hoang", "hoang123")
        self._submit_address(at, "280 an duong vuong", "ben xe buyt sai gon", online=False, seq=10)
        self.assertFalse(at.exception, at.exception)

        hoang = authenticate_user(self.engine, "hoang", "hoang123")
        assert hoang is not None
        hist = list_search_history(self.engine, hoang["id"], limit=5)
        self.assertTrue(hist)
        # Ô tìm kiếm gần đây phải nhận tên vị trí thật đã phân giải chứ không giữ nguyên chuỗi thô
        self.assertNotEqual(hist[0]["origin_query"], "280 an duong vuong")
        self.assertIn("Trạm", hist[0]["origin_query"])

        # Kiểm tra nút đảo chiều cạnh bên từ component
        at.session_state["addr_search_box"] = {
            "draft": None,
            "swap": {
                "start": hist[0]["dest_query"],
                "end": hist[0]["origin_query"],
                "start_place": None,
                "end_place": None,
                "seq": 55,
            },
        }
        at.run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["addr_start"], hist[0]["dest_query"])

        # Bấm pill 'Thêm địa điểm quen thuộc' rồi lưu nhanh từ place_picker_box kèm tọa độ thật
        at.session_state["addr_search_box"] = {
            "draft": None,
            "toggle_fav": {"start": at.session_state["addr_start"], "seq": 88},
        }
        at.run()
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(at.session_state["addr_show_fav_form"])

        # Chọn loại 'Khác' và tự nhập tên địa điểm tùy chỉnh
        at.radio(key="new_fp_cat").set_value("other").run()
        self.assertFalse(at.exception, at.exception)

        at.session_state["new_fp_addr_box"] = {
            "draft": None,
            "submit": {
                "name": "Đại học Sư phạm",
                "text": "Trường Đại học Sư phạm TP.HCM, 280 An Dương Vương, Quận 5",
                "place": {
                    "label": "Trường Đại học Sư phạm TP.HCM, 280 An Dương Vương, Quận 5",
                    "lat": 10.7613,
                    "lon": 106.6822,
                },
                "seq": 99,
            },
        }
        at.run()
        self.assertFalse(at.exception, at.exception)
        fps = list_favorite_places(self.engine, hoang["id"])
        self.assertTrue(any(fp["label"] == "Đại học Sư phạm" and fp["lat"] is not None for fp in fps))

        # Mở lại bảng quản lý địa điểm đã lưu -> không còn nút Đi/Đến hay câu '(theo thứ tự...)'
        at.session_state["addr_search_box"] = {
            "draft": None,
            "toggle_fav": {"start": at.session_state["addr_start"], "seq": 101},
        }
        at.run()
        self.assertFalse(any(b.label in ("Đi", "Đến") for b in at.button))
        self.assertFalse(any("theo thứ tự" in c.value for c in at.caption))

    def test_ui_dashboard_and_lookup_render(self) -> None:
        at = self._login("huy", "huy123")

        at.sidebar.radio[0].set_value("dashboard").run()
        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertGreaterEqual(len(at.metric), 4)

        at.sidebar.radio[0].set_value("lookup").run()
        self.assertEqual(len(at.exception), 0, at.exception)
        labels = [s.label for s in at.selectbox]
        self.assertIn("Chiều hoặc biến thể", labels)
        self.assertIn("Chọn tuyến", labels)

    def test_ui_weekend_default_date_and_my_trips_zero_wait_flow(self) -> None:
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None
        sat = datetime(2026, 12, 12, 9, 0, tzinfo=DEFAULT_TZ)
        with patch("src.ui.page_planner.now_vn", return_value=sat):
            picked_date, shifted = _default_target_date(self.engine, huy["id"])
        self.assertTrue(shifted)
        self.assertEqual(picked_date.weekday(), 0)

        # Kiểm tra luồng UI Chuyến của tôi: tạo dự kiến -> bắt đầu -> hoàn tất với chờ 0 phút
        hoang = authenticate_user(self.engine, "hoang", "hoang123")
        assert hoang is not None
        create_manual_trip(
            self.engine,
            hoang["id"],
            route_label="Nhà → Trường (Zero Wait)",
            origin_name="Nhà",
            dest_name="Trường",
            status="planned",
            target_arrival_at=now_vn() + timedelta(minutes=30),
            planned_minutes=30.0,
            data_source="real",
        )
        at = self._login("hoang", "hoang123")
        at.sidebar.radio[0].set_value("my_trips").run()
        self.assertEqual(len(at.exception), 0, at.exception)

        start_btn = [b for b in at.button if b.label == "▶️ Bắt đầu chuyến ngay"][0]
        start_btn.click().run()
        self.assertEqual(len(at.exception), 0, at.exception)

        wait_chk = [c for c in at.checkbox if c.label == "Ghi phút chờ xe"][0]
        wait_chk.set_value(True).run()
        done_btn = [b for b in at.button if b.label == "✅ Đã đến nơi"][0]
        done_btn.click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        # Chuyến dưới 2 phút phải hỏi xác nhận trước khi chốt
        self.assertTrue(any("chưa tới 2 phút" in w.value for w in at.warning))
        force_btn = next(b for b in at.button if b.label == "✅ Đúng, vẫn xác nhận đã đến nơi")
        force_btn.click().run()
        self.assertEqual(len(at.exception), 0, at.exception)
        hoang = authenticate_user(self.engine, "hoang", "hoang123")
        assert hoang is not None
        completed = list_trips(self.engine, hoang["id"], status="completed", limit=1)[0]
        self.assertEqual(completed["wait_minutes"], 0.0)

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 0, 10, tzinfo=DEFAULT_TZ))
    def test_ui_night_walk_600m_allowed(self, _now) -> None:
        at = self._login("hoang", "hoang123")
        self._submit_address(at, "10.77060, 106.69738", "10.77600, 106.69738", online=False, seq=3)
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(any("đi bộ thẳng" in info.value.lower() for info in at.info))
        self.assertFalse(any("Chưa có trạm đang khai thác" in w.value for w in at.warning))
        save_btn = next(b for b in at.button if "Lưu chuyến dự kiến" in b.label)
        save_btn.click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(at.success)

        hoang = authenticate_user(self.engine, "hoang", "hoang123")
        assert hoang is not None
        latest_planned = list_trips(self.engine, hoang["id"], status="planned", limit=1)[0]
        self.assertIsNotNone(_build_trip_map_option(self.engine, latest_planned))

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 8, 30, tzinfo=DEFAULT_TZ))
    def test_ui_close_walk_450m_can_save_and_restore_map(self, _now) -> None:
        at = self._login("hoang", "hoang123")
        self._submit_address(at, "10.77060, 106.69738", "10.77160, 106.69738", online=False, seq=4)
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(any("đi bộ thẳng" in s.value.lower() for s in at.success))

        save_btn = next(b for b in at.button if "Lưu chuyến dự kiến" in b.label)
        save_btn.click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(any("đã có trong Chuyến của tôi" in s.value for s in at.success))

        hoang = authenticate_user(self.engine, "hoang", "hoang123")
        assert hoang is not None
        latest_planned = list_trips(self.engine, hoang["id"], status="planned", limit=1)[0]
        self.assertIsNotNone(_build_trip_map_option(self.engine, latest_planned))

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 6, 0, tzinfo=DEFAULT_TZ))
    def test_ui_planner_unchecking_demo_samples_updates_coaching_card(self, _now) -> None:
        at = self._login("huy", "huy123")
        at.segmented_control[0].set_value("Ga và trạm quen thuộc")
        at.radio(key="planner_clock").set_value("Đến trước").run()
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(any("Ridge" in m.value for m in at.markdown))

        demo_chk = next(c for c in at.checkbox if "dữ liệu mẫu minh họa" in c.label)
        demo_chk.set_value(False).run()
        self.assertFalse(at.exception, at.exception)
        self.assertFalse(any("Ridge" in m.value for m in at.markdown))

    def test_ui_adaptive_theme_modes_switching(self) -> None:
        at = self._login("huy", "huy123")
        # Chuyển sang Tối Dịu Mắt qua dropdown thu gọn
        theme_box = next(s for s in at.selectbox if s.label == "Chế độ hiển thị")
        theme_box.set_value("nightCommuteDark").run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["ui_theme_mode"], "nightCommuteDark")
        self.assertTrue(any("#0D1317" in m.value for m in at.markdown))

        # Chuyển sang Chế độ Gọn & Rõ (AAA · 60px touch target)
        theme_box = next(s for s in at.selectbox if s.label == "Chế độ hiển thị")
        theme_box.set_value("easyViewHighContrast").run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["ui_theme_mode"], "easyViewHighContrast")
        self.assertTrue(any("60px" in m.value for m in at.markdown))

    def test_ui_f5_restores_login_for_30_days_and_logout_prevents_auto_login(self) -> None:
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None
        tok = create_session_token(self.engine, huy["id"])
        assert tok is not None

        # 1. Mô phỏng F5 khi trình duyệt có sẵn cookie sg_auth_token -> vào thẳng app không cần đăng nhập lại
        with patch("src.ui.auth_widget._cookie_token", return_value=tok):
            at = AppTest.from_file(str(ROOT_DIR / "app.py"), default_timeout=20)
            at.run()
            self.assertFalse(at.exception, at.exception)
            self.assertEqual(at.session_state["auth_user_id"], huy["id"])
            self.assertTrue(any("huy" in c.value for c in at.caption))

            # Bấm Đăng xuất -> phải thoát hẳn kể cả khi cookie cũ chưa kịp xóa trước rerun
            logout_btn = next(b for b in at.button if b.label == "Đăng xuất")
            logout_btn.click().run()
            self.assertFalse(at.exception, at.exception)
            self.assertNotIn("auth_user_id", at.session_state)
            self.assertTrue(at.session_state["auth_logged_out"])

        # 2. Mô phỏng trường hợp không có cookie nhưng localStorage còn token -> tự khôi phục đăng nhập
        at2 = AppTest.from_file(str(ROOT_DIR / "app.py"), default_timeout=20)
        at2.session_state["auth_persist_bridge"] = {"token": tok}
        at2.run()
        self.assertFalse(at2.exception, at2.exception)
        self.assertEqual(at2.session_state["auth_user_id"], huy["id"])

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 8, 30, tzinfo=DEFAULT_TZ))
    def test_ui_no_redundant_dest_select_and_always_on_map_pick(self, _now) -> None:
        at = self._login("hoang", "hoang123")
        # Bản đồ luôn hiển thị toàn thời gian nên không còn nút "Chọn từ bản đồ"
        self.assertFalse(any("Chọn từ bản đồ" in b.label for b in at.button))

        # Gửi truy vấn không kèm start_place/end_place -> không sinh selectbox thừa bên phải
        self._submit_address(at, "280 an duong vuong", "ben xe buyt sai gon", online=False, seq=2)
        self.assertFalse(at.exception, at.exception)
        self.assertFalse(any(s.label in ("Chọn điểm đi", "Chọn điểm đến") for s in at.selectbox))
        self.assertFalse(any("Chọn từ bản đồ" in b.label for b in at.button))
        self.assertTrue(any("Bản đồ lộ trình" in m.value for m in at.markdown))

        # Xóa 1 trong 2 ô địa điểm -> phải làm mới, xóa bỏ kế hoạch chuyến và bản đồ lộ trình cũ
        at.session_state["addr_search_box"] = {
            "draft": None,
            "clear_field": {
                "field": "end",
                "start": at.session_state["addr_start"],
                "end": "",
                "start_place": at.session_state.get("addr_start_place"),
                "end_place": None,
                "seq": 4,
            },
        }
        at.run()
        self.assertFalse(at.exception, at.exception)
        self.assertNotIn("address_query", at.session_state)
        self.assertNotIn("address_result", at.session_state)
        self.assertFalse(any("Bản đồ lộ trình" in m.value for m in at.markdown))

        # city_map nhẹ gọn không phụ thuộc FastMarkerCluster ngoài
        from src.ui.map_view import city_map

        city_html = city_map().get_root().render()
        self.assertNotIn("markercluster", city_html.lower())
        self.assertIn("Metro số 1", city_html)

    def test_ui_senior_ux_nav_easy_view_cancel_and_stats_default(self) -> None:
        at = self._login("huy", "huy123")
        # 1. Thông báo chào mừng sau đăng nhập vẫn còn qua rerun + thanh điều hướng phẳng 4 mục trên đỉnh trang
        self.assertTrue(any("Xin chào" in s.value for s in at.success))
        self.assertTrue(any(b.label == "✓ 🧭 Tìm đường" for b in at.button))
        for expected_nav in ("🚌 Chuyến của tôi", "📊 Thống kê", "🔎 Tra cứu tuyến"):
            self.assertTrue(any(b.label == expected_nav for b in at.button))

        # 2. Nút bật nhanh 'Aa Chữ to & Rõ' ngay trên header
        easy_btn = next(b for b in at.button if b.label == "Aa Chữ to & Rõ")
        easy_btn.click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["ui_theme_mode"], "easyViewHighContrast")
        self.assertTrue(any(b.label == "✓ Đang bật Chữ to" for b in at.button))

        # 3. Chuyển sang Thống kê qua thanh điều hướng phẳng (mặc định lọc nhật ký thực tế)
        next(b for b in at.button if b.label == "📊 Thống kê").click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["nav_page"], "dashboard")
        self.assertEqual(at.session_state["dash_source_filter"], "real")

        # 4. Chuyển sang Chuyến của tôi qua thanh điều hướng phẳng
        next(b for b in at.button if b.label == "🚌 Chuyến của tôi").click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["nav_page"], "my_trips")
        # Form sửa/xóa không dựng sẵn khi chưa bấm '✏️ Sửa / Xóa'
        self.assertFalse(any(c.label == "Xác nhận xóa chuyến đi này" for c in at.checkbox))

        # Kiểm tra nút '❌ Hủy chuyến đang đi' xóa luôn chuyến (không còn ở mục Dự kiến)
        huy = authenticate_user(self.engine, "huy", "huy123")
        assert huy is not None
        planned_before = len(list_trips(self.engine, huy["id"], status="planned"))
        start_btns = [b for b in at.button if b.label == "▶️ Bắt đầu chuyến ngay"]
        if start_btns:
            start_btns[0].click().run()
            self.assertFalse(at.exception, at.exception)
            cancel_btn = next(b for b in at.button if b.label == "❌ Hủy chuyến đang đi")
            cancel_btn.click().run()
            self.assertFalse(at.exception, at.exception)
            self.assertTrue(any("Đã hủy chuyến đang đi" in i.value for i in at.info))
            self.assertEqual(len(list_trips(self.engine, huy["id"], status="planned")), planned_before - 1)

        # 5. Bấm '🔍 Tìm đường ngay' từ Hành trình đã lưu -> mở Tìm đường với tuyến đã lưu
        use_sr_btns = [b for b in at.button if b.label == "🔍 Tìm đường ngay"]
        if use_sr_btns:
            use_sr_btns[0].click().run()
            self.assertFalse(at.exception, at.exception)
            self.assertEqual(at.session_state["nav_page"], "planner")

    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 8, 30, tzinfo=DEFAULT_TZ))
    def test_ui_address_save_favorite_route_and_popup_notifications(self, _now) -> None:
        at = self._login("hoang", "hoang123")
        hoang = authenticate_user(self.engine, "hoang", "hoang123")
        assert hoang is not None

        self._submit_address(at, "10.7603, 106.6823", "10.7706, 106.69738", online=False, seq=21)
        self.assertFalse(at.exception, at.exception)

        confirm_btn = next(b for b in at.button if b.label == "Xác nhận lưu")
        count_before = len(list_saved_routes(self.engine, hoang["id"]))
        confirm_btn.click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(len(list_saved_routes(self.engine, hoang["id"])), count_before + 1)
        self.assertTrue(
            any("Đã lưu hành trình quen thuộc" in s.value for s in at.success)
            or any("thành công" in t.value for t in at.toast)
        )

        # Lưu lại đúng hành trình đó -> không tạo trùng, hiện pop-up 'đã được lưu'
        confirm_btn = next(b for b in at.button if b.label == "Xác nhận lưu")
        confirm_btn.click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(len(list_saved_routes(self.engine, hoang["id"])), count_before + 1)
        self.assertTrue(
            any("đã được lưu" in i.value for i in at.info)
            or any("đã lưu trước đó" in t.value for t in at.toast)
        )

    @patch("src.services.trip_manager.now_vn", return_value=datetime(2026, 12, 14, 8, 30, tzinfo=DEFAULT_TZ))
    @patch("src.ui.page_my_trips.now_vn", return_value=datetime(2026, 12, 14, 8, 30, tzinfo=DEFAULT_TZ))
    @patch("src.ui.page_planner.now_vn", return_value=datetime(2026, 12, 14, 8, 30, tzinfo=DEFAULT_TZ))
    def test_ui_popup_nav_to_my_trips_and_reset_planner_after_cancel_or_complete(self, _now_p, _now_m, _now_t) -> None:
        u = create_user(self.engine, "u_popup_cancel", "Popup Cancel User", "pass1234")
        at = self._login("u_popup_cancel", "pass1234")
        self._submit_address(at, "10.7603, 106.6823", "10.7706, 106.69738", online=False, seq=31)
        self.assertFalse(at.exception, at.exception)

        next(b for b in at.button if "Lưu chuyến dự kiến" in b.label).click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertIn("addr_save_planned_trip_saved_id", at.session_state)

        # Bấm nút '🚌 Mở Chuyến của tôi' ngay trên pop-up -> phải chuyển sang trang Chuyến của tôi
        popup_nav = next(b for b in at.button if b.label == "🚌 Mở Chuyến của tôi")
        popup_nav.click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(at.session_state["nav_page"], "my_trips")
        self.assertTrue(any("Chuyến của tôi" in s.value for s in at.subheader))

        # Bắt đầu rồi kiểm tra hướng dẫn chi tiết từng chặng có sẵn ngay tại Chuyến của tôi
        next(b for b in at.button if b.label == "▶️ Bắt đầu chuyến ngay").click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertTrue(any("Hướng dẫn từng bước" in c.value for c in at.caption))
        self.assertTrue(any("Chặng 1:" in m.value for m in at.markdown))
        next(b for b in at.button if b.label == "❌ Hủy chuyến đang đi").click().run()
        self.assertFalse(at.exception, at.exception)
        self.assertEqual(list_trips(self.engine, u["id"], status="all"), [])
        self.assertFalse(any("CHUYẾN DỰ KIẾN SẮP TỚI" in m.value for m in at.markdown))
        self.assertFalse(any(b.label == "▶️ Bắt đầu chuyến ngay" for b in at.button))
        self.assertNotIn("addr_save_planned_trip_saved_id", at.session_state)
        self.assertNotIn("address_query", at.session_state)

        at.sidebar.radio[0].set_value("planner").run()
        self.assertFalse(at.exception, at.exception)
        self.assertFalse(any("Mở Chuyến của tôi để bấm Bắt đầu" in b.label for b in at.button))


if __name__ == "__main__":
    unittest.main()
