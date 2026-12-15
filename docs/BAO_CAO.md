# BÁO CÁO ĐỒ ÁN CUỐI KỲ MÔN PYTHON
## Sài Gòn – Di Chuyển Xanh

**Thành viên thực hiện:** Hồ Quốc Huy & Võ Nguyễn Minh Hoàng  
**Công nghệ:** Python 3.11+, Streamlit (`1.55.0+`, kiểm thử trên `1.68.0`), Pandas, Folium, Plotly, PostgreSQL 15+ (fallback SQLite), SQLAlchemy Core, Psycopg 3, scikit-learn

---

## 1. Bài toán và mục tiêu
Sinh viên và người dân TP.HCM đi học, đi làm bằng xe buýt và Metro số 1 thường đối mặt với sự biến động thời gian chờ xe và chuyển tuyến, dẫn đến khó xác định giờ rời nhà hợp lý. **Sài Gòn – Di Chuyển Xanh** là ứng dụng web ưu tiên điện thoại, thiết kế thân thiện đa thế hệ (bảng màu **Đồng Xanh Minh Bạch – Harvest Daylight** chuẩn WCAG 2.2) giúp người dùng:
1. Tìm đường đa phương thức (Đi bộ – Xe buýt – Metro) theo **Địa chỉ tiếng Việt / GPS / Chạm bản đồ** trên mạng lưới mở rộng TP.HCM hoặc theo **Ga và trạm quen thuộc** trong đồ thị chuẩn hóa.
2. Tra cứu mạng lưới OpenStreetMap (176 mã buýt, 341 quan hệ tuyến, Metro số 1) và thứ tự 178 lượt trạm buýt cùng 14 ga Metro.
3. Ghi nhận nhật ký chuyến đi thực tế trên điện thoại (`Dự kiến → Bắt đầu chuyến → Đã đến nơi` hoặc `Hủy chuyến đang đi`) lưu trực tiếp vào PostgreSQL, kèm hướng dẫn chi tiết từng chặng và đọc giọng nói tiếng Việt.
4. Gợi ý **giờ nên xuất phát** theo hai chế độ **Ngày thường (Trung vị)** và **Đi sớm cho chắc / Hôm nay đi thi (Phân vị 90 – P90)** kèm biểu đồ giải thích trực quan **Vì sao chọn giờ này?** và dự đoán học máy `Ridge`.
5. Theo dõi chi phí theo tuần, số chuyến theo tuyến, tỷ lệ đúng giờ, khung giờ nhanh nhất và chênh lệch thời gian dự kiến – thực tế trên Dashboard.

## 2. Phân định rõ phần kế thừa và phần phát triển mới

### 2.1. Phần kế thừa từ Project-CK (Đồ án AI Nhóm 24 – Chức năng 1, Phạm Đỗ Nhật Tâm)
- Thuật toán định tuyến cốt lõi UCS/A* trong `src/routing.py`.
- Mô hình phân loại độ trễ Naive Bayes trên tập mô phỏng trong `src/delay.py`.
- Bộ kiểm thử định tuyến gốc `test_routing.py` (15 ca) và CLI minh họa `demo.py` / `src/route_demo.py`.
- Bộ snapshot dữ liệu nền trong `data/sample/` (14 ga Metro, bảng vé QĐ 5327/QĐ-UBND, 178 dòng thứ tự trạm buýt, đồ thị đa phương thức mẫu và tập trễ mô phỏng).

### 2.2. Phần nhóm phát triển mới cho đồ án cuối kỳ môn Python
- **M01 – Kiểm kê nguồn dữ liệu & phạm vi (`src/data_catalog.py`, `docs/M01_nguon_du_lieu.md`, `docs/BAN_DO.md`)**: kiểm tra tự động tọa độ, tuyến–chiều, điểm nối buýt–Metro, tách rõ dữ liệu đủ tìm đường vs chỉ tra cứu vs mô phỏng; đồng thời tổng hợp nguồn mở rộng `data/hcm_transit/` và `data/osm/`.
- **M02 – Schema & kết nối PostgreSQL (`src/db/schema.py`, `src/db/connection.py`, `db/schema.sql`)**: **11 bảng quan hệ** với SQLAlchemy Core + Psycopg 3 (mạng lưới 5 bảng: `routes`, `stops`, `route_stops`, `route_edges`, `fares`; người dùng & nhật ký 6 bảng: `users`, `saved_routes`, `trips`, `trip_legs`, `favorite_places`, `search_history`), khóa ngoại, khóa duy nhất, `CHECK` constraints và chuẩn múi giờ `Asia/Ho_Chi_Minh`.
- **M03 – Pipeline làm sạch & nhập dữ liệu (`src/etl/clean_and_load.py`, `scripts/load_data.py`)**: dùng Pandas chuẩn hóa mã tuyến, tên trạm, chuyển ma trận vé 14×14 (`cash`/`cashless`) thành 392 bản ghi OD, nạp idempotent giữ nguyên số bản ghi khi chạy lại.
- **M04 – Bộ lập lộ trình đa tiêu chí (`src/services/route_planner.py`, `city_planner.py`, `walking.py`, `service_hours.py`, `local_walk.py`, `osm_network.py`)**:
  - Chế độ *Ga và trạm quen thuộc*: chuyển dữ liệu PostgreSQL sang đồ thị cho UCS/A*, gộp nhãn khi các tiêu chí trùng phương án, gom chặng gọn cho giao diện, xử lý thiếu bảng vé và ngắt kết nối.
  - Chế độ *Địa chỉ*: Dijkstra theo giờ khởi hành hoặc giờ đến trên 4.347 trạm đang khai thác (115+ mã buýt có lịch chạy + Metro 1 + đi bộ OSRM/OSM cục bộ), tìm kiếm tiếng Việt Photon + 14 ga Metro + 14 địa danh TP.HCM, so sánh 4 tiêu chí (thêm *Ít đi bộ nhất*), cảnh báo rào cản đi bộ và phương án chậm bất thường.
- **M05 – Trang Tìm đường, bản đồ Folium & hệ thống giao diện (`src/ui/page_planner.py`, `address_planner.py`, `place_search.py`, `searchable_select.py`, `itinerary.py`, `map_view.py`, `theme.py`)**: bố cục ưu tiên điện thoại, bảng màu **Đồng Xanh Minh Bạch (Harvest Daylight)** 3 chế độ (`Sáng`, `Tối`, `Chữ Lớn & Rõ`), nút bật nhanh `Aa Chữ to & Rõ` trên navbar 2 dải liền khối, nút GPS `📍 Vị trí hiện tại`, `LiveGPSControl` 44px, chấm chọn điểm trên bản đồ, đọc giọng nói tiếng Việt và gửi tin nhắn người thân.
- **M06 – Xác thực & cô lập dữ liệu (`src/services/auth.py`, `src/ui/auth_widget.py`)**: băm mật khẩu PBKDF2-HMAC-SHA256, ánh xạ `user_id`, kiểm tra quyền sở hữu trên mọi thao tác đọc/sửa/xóa, hỗ trợ tự đăng ký, giữ phiên 30 ngày bằng token HMAC-SHA256 qua cookie + `localStorage` kèm cờ chặn auto-login sau khi đăng xuất.
- **M07 & M08 – Quản lý chuyến, địa điểm & trang Chuyến của tôi (`src/services/trip_manager.py`, `user_places.py`, `src/ui/page_my_trips.py`)**: lưu hành trình quen thuộc (cả chế độ Địa chỉ `ADDR:` và ga/trạm), mã hóa tọa độ tự do `GEO:lat,lon`, quản lý `favorite_places` và `search_history`, vòng đời `Dự kiến → Đang đi → Đã đến`, `cancel_active_trip()`, xác nhận khi chốt chuyến `< 2 phút`, chống bấm lặp, phân biệt vé `0 đ` và chưa ghi tiền, hướng dẫn chi tiết từng chặng & bản đồ ngay trong *Chuyến của tôi*, đi lại chuyến (`clone_trip_as_planned`), lọc nâng cao & phân trang 6 chuyến/trang.
- **M09 & M10 – Gợi ý giờ xuất phát, ML mở rộng & biểu đồ Plotly (`src/services/departure_advisor.py`, `src/services/ml_predictor.py`, `src/ui/explain_chart.py`)**: tính trung vị / P90 theo hành trình, loại ngày và khung giờ; xử lý lùi sang ngày hôm trước và fallback khi thiếu mẫu; mở rộng hồi quy `Ridge` (`scikit-learn`) dự đoán thời lượng và đánh giá MAE theo thời gian so với baseline trung vị; biểu đồ Plotly giải thích từ cùng nguồn dữ liệu.
- **M11 – Dashboard thống kê (`src/services/dashboard_stats.py`, `src/ui/page_dashboard.py`)**: mặc định lọc `Chỉ nhật ký của tôi (Thực tế)` (kèm nút xem thử dữ liệu mẫu), 4 thẻ KPI phân màu, 3 thẻ insight, lưới biểu đồ Plotly đóng khung, khối kiểm chứng giờ xuất phát tương tác và khối Học máy mở rộng.
- **M12 & M13 – Tích hợp, kiểm thử & đóng gói (`app.py`, `page_lookup.py`, `scripts/setup_demo.py`, `tests/`, tài liệu & README)**.

## 3. Kiến trúc dữ liệu và luồng xử lý
```
CSV / JSON / GeoJSON (data/sample/, data/hcm_transit/, data/osm/)
        │
        ├──► [M03: Pandas ETL] ──► PostgreSQL (SQLAlchemy Core + Psycopg 3: 11 bảng)
        │                                  │
        │                                  ├──► [M04: UCS/A* đa tiêu chí] ──► [M05: Tìm đường Ga/Trạm]
        │                                  ├──► [M06/M07: Auth 30d + Trips/Places] ─► [M08: Chuyến của tôi]
        │                                  └──► [M09/M11: Pandas + scikit-learn] ─► [M10/M11: Plotly Giải thích & Dashboard]
        │
        └──► [M04 mở rộng: city_planner + OSRM/OSM + Photon] ──► [M05: Tìm đường Địa chỉ + GPS + Tra cứu OSM]
```

## 4. Kết quả kiểm thử
- `python -m unittest -v test_routing`: **15/15** ca đạt.
- `python -m unittest discover -s tests -p "test_*.py" -v`: **56/56** ca đạt qua 4 tệp kiểm thử (`test_all_modules.py`: 10, `test_city_planner.py`: 10, `test_improvements.py`: 19, `test_ui_app.py`: 17) — tổng cộng **71/71** ca tự động đạt 100%.
- Đã kiểm chứng ví dụ chuẩn: giờ cần có mặt `07:30`, trung vị `34` phút → gợi ý `06:56`; P90 `45` phút → gợi ý `06:45` (dự phòng `+11` phút).

## 5. Hạn chế và hướng phát triển
- Thời gian chạy giữa các ga và cạnh đi bộ trong đồ thị mẫu dựa trên snapshot ước tính từ Project-CK; phần mở rộng toàn thành phố dùng thời gian vận hành tham chiếu trong `variants.csv` và `departures.csv`; cần tiếp tục thu thập thêm nhật ký thực tế của người dùng để thay thế dần ước tính.
- Chưa kết nối API vị trí xe buýt thời gian thực (GTFS-RT); có thể mở rộng khi có nguồn dữ liệu mở chính thức.
