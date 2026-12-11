# BẢNG PHÂN CÔNG VÀ THEO DÕI TIẾN ĐỘ (M01–M13)

**Thành viên thực hiện:** Hồ Quốc Huy (Huy) & Võ Nguyễn Minh Hoàng (Hoàng)

| Module | Tên module | Phụ trách | Tệp mã nguồn / tài liệu chính | Trạng thái |
| --- | --- | --- | --- | --- |
| **M01** | Nguồn dữ liệu và phạm vi | Huy | `src/data_catalog.py`, `data/catalog/data_sources.json`, `docs/M01_nguon_du_lieu.md` | ✅ Đã kiểm thử |
| **M02** | Schema và kết nối PostgreSQL | Hoàng | `src/db/schema.py`, `src/db/connection.py`, `db/schema.sql`, `.env.example` | ✅ Đã kiểm thử |
| **M03** | Làm sạch và nhập dữ liệu | Huy | `src/etl/clean_and_load.py`, `scripts/load_data.py` | ✅ Đã kiểm thử |
| **M04** | Tìm đường và so sánh phương án | Huy | `src/routing.py` (kế thừa), `src/services/route_planner.py` | ✅ Đã kiểm thử |
| **M05** | Lập hành trình và bản đồ trên điện thoại | Huy | `src/ui/map_view.py`, `src/ui/page_planner.py` | ✅ Đã kiểm thử |
| **M06** | Đăng nhập và dữ liệu theo người dùng | Hoàng | `src/services/auth.py`, `src/ui/auth_widget.py` | ✅ Đã kiểm thử |
| **M07** | Lưu hành trình và quản lý chuyến | Hoàng | `src/services/trip_manager.py` | ✅ Đã kiểm thử |
| **M08** | Trang Chuyến của tôi | Hoàng | `src/ui/page_my_trips.py` | ✅ Đã kiểm thử |
| **M09** | Gợi ý giờ xuất phát (+ ML mở rộng) | Huy | `src/services/departure_advisor.py`, `src/services/ml_predictor.py` | ✅ Đã kiểm thử |
| **M10** | Biểu đồ giải thích giờ đi | Huy | `src/ui/explain_chart.py` | ✅ Đã kiểm thử |
| **M11** | Dashboard thống kê | Hoàng | `src/services/dashboard_stats.py`, `src/ui/page_dashboard.py` | ✅ Đã kiểm thử |
| **M12** | Tích hợp và kiểm thử luồng chính | Huy | `app.py`, `src/ui/page_lookup.py`, `tests/test_all_modules.py`, `docs/M12_kiem_thu_tich_hop.md` | ✅ Đã kiểm thử |
| **M13** | Đóng gói, tài liệu và demo | Hoàng | `README.md`, `requirements.txt`, `scripts/setup_demo.py`, `docs/BAO_CAO.md`, `docs/KICH_BAN_DEMO.md`, `docs/PHAN_CONG.md` | ✅ Đã kiểm thử |
