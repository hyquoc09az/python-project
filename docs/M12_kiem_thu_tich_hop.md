# M12. Tích hợp và kiểm thử luồng chính

## 1. Kịch bản kiểm thử xuyên suốt (End-to-End)

Bộ kiểm thử tự động gồm **71 ca kiểm thử** nằm tại:
- `test_routing.py`: **15 ca** kiểm thử thuật toán UCS/A*, vé, chuyển tuyến, Naive Bayes kế thừa từ Project-CK.
- `tests/` (**56 ca** thuộc 4 tệp):
  - `tests/test_all_modules.py` (**10 ca**): bao phủ luồng chuẩn M01–M12 từ kiểm kê nguồn đến Dashboard và đối chiếu hình học OSM.
  - `tests/test_city_planner.py` (**10 ca**): tìm đường theo địa chỉ TP.HCM, khung giờ hoạt động, qua nửa đêm, trích đoạn đi bộ OSM cục bộ và xử lý timeout mạng.
  - `tests/test_improvements.py` (**19 ca**): kiểm tra tương phản WCAG của 3 chế độ theme Harvest Daylight, `favorite_places`, `search_history`, `clone_trip_as_planned`, dự đoán `Ridge`, địa danh & ga Metro cục bộ, khớp ranh giới từ và `cancel_active_trip()`.
  - `tests/test_ui_app.py` (**17 ca**): kiểm thử giao diện Streamlit qua `AppTest` cho đăng nhập/đăng xuất & giữ phiên 30 ngày, điều hướng navbar phẳng, nút `Aa Chữ to & Rõ`, pop-up thông báo, mặc định Thống kê `"real"`, hủy chuyến đang đi, lọc hành trình và trang Tra cứu.

### Luồng chính đã kiểm tra
1. **Kiểm kê nguồn (M01)**: xác minh 14 ga Metro, 178 dòng thứ tự trạm buýt, 36 đỉnh & 67 cạnh đa phương thức, bảng vé 14×14 tiền mặt và không tiền mặt (`issues = 0`).
2. **Schema & ràng buộc (M02)**: kiểm tra đủ **11 bảng** (`routes`, `stops`, `route_stops`, `route_edges`, `fares`, `users`, `saved_routes`, `trips`, `trip_legs`, `favorite_places`, `search_history`), chặn trùng khóa chính/khóa duy nhất (`IntegrityError`), chặn khóa ngoại tham chiếu sai và chuẩn hóa múi giờ `Asia/Ho_Chi_Minh (+07:00)`.
3. **Làm sạch & nhập dữ liệu (M03)**: kiểm tra Pandas ETL nhập đủ 14 ga Metro, 178 dòng thứ tự trạm buýt, 67 cạnh, 392 dòng vé Metro + vé đồng giá buýt; chạy lại lần 2 giữ nguyên số bản ghi (idempotent).
4. **Tìm đường đa tiêu chí & Địa chỉ TP.HCM (M04)**:
   - Ga/trạm (PostgreSQL): chạy lại ca đối chiếu `B154_BINH_KHANH → B156V_GA_HOA_HUNG` (52,16 phút, 17.000đ, 2 lần chuyển), so sánh vé tiền mặt vs không tiền mặt (chênh 1.000đ), kiểm tra gộp nhãn, thiếu bảng vé và trạm cô lập không có đường nối.
   - Địa chỉ (`city_planner.py`): kiểm tra tìm trạm trong 1,5 km, lọc trạm đang khai thác, kiểm tra khung giờ vận hành từng chặng, xử lý quá nửa đêm và lối đi bộ OSM cục bộ khi offline.
5. **Bản đồ Folium & giao diện Đồng Xanh Minh Bạch (M05)**: dựng bản đồ đầy đủ nền OpenStreetMap, màu riêng cho Metro (`#C2410C`), Xe buýt (`#0058B3`), Đi bộ (`#435247`), điểm chuyển tuyến Vàng Chỉ Dẫn (`#EAB308`), kiểm tra độ tương phản WCAG 2.2 trên cả 3 chế độ theme.
6. **Xác thực, phiên 30 ngày & cô lập người dùng (M06)**: hai tài khoản `huy` và `hoang` không thể đọc, sửa, bắt đầu hay xóa chuyến hoặc địa điểm yêu thích của nhau (`PermissionError`); tải lại trang (F5) khôi phục phiên từ token HMAC-SHA256; đăng xuất đặt cờ `auth_logged_out` chặn auto-login ngay rerun sau.
7. **Quản lý chuyến, thao tác lặp & UX phổ thông (M07–M08)**: chuyển trạng thái `Dự kiến → Đang đi → Đã đến`, bấm lặp `Bắt đầu chuyến` và `Đã đến nơi` giữ nguyên dấu thời gian gốc; hỗ trợ `cancel_active_trip()` đưa chuyến đang đi về lại `planned`; xóa chuyến xóa luôn các chặng trong `trip_legs`; lưu metadata `ADDR:` và mã hóa điểm tự do `GEO:lat,lon`; phân biệt hiển thị vé `0 đ (Miễn phí / 0 đồng)` với `Chưa ghi tiền`.
8. **Gợi ý giờ xuất phát & biểu đồ Plotly (M09–M10)**:
   - Ca chuẩn: cần có mặt `07:30`, trung vị `34` phút → `06:56`; `P90 = 45` phút → `06:45` (dự phòng `+11` phút).
   - Ca lùi sang ngày hôm trước: cần có mặt `00:10`, ước tính `30` phút → `23:40` ngày hôm trước (`crossed_previous_day = True`).
   - Ca thiếu mẫu (`n < ngưỡng`): fallback về ước tính từ đồ thị kèm số quan sát.
   - Biểu đồ Plotly nhận trực tiếp kết quả tính toán từ M09 nên tiêu đề và các đường mốc khớp tuyệt đối.
9. **Dashboard thống kê & Học máy mở rộng (M11)**: chỉ tính thời lượng từ chuyến `completed`, tổng tiền chỉ tính từ chuyến đã nhập tiền (tính hợp lệ vé `0` đồng), cập nhật ngay sau thêm/sửa/xóa; mặc định lọc `real` và có nút xem thử dữ liệu mẫu; đánh giá hồi quy `Ridge` (MAE) so với baseline trung vị theo thứ tự thời gian.

## 2. Phân biệt dữ liệu minh họa và nhật ký thực tế

- Mọi bản ghi mẫu khởi tạo từ `scripts/setup_demo.py` đều có cột `data_source = 'demo_sample'`.
- Mọi chuyến người dùng lưu từ giao diện `Tìm đường` hoặc `Chuyến của tôi` đều có `data_source = 'real'`.
- Trên Dashboard mặc định lọc `Chỉ nhật ký của tôi (Thực tế)` (`real`) và cho phép bấm xem thử dữ liệu mẫu; trên trang Tìm đường có tùy chọn tính gợi ý kèm dữ liệu mẫu khi chưa đủ nhật ký thật; trong Nhật ký chuyến có checkbox `Hiện chuyến mẫu`.
- Mô hình độ trễ Naive Bayes luôn hiển thị nhãn **Dữ liệu mô phỏng** khi bật.

## 3. Danh sách vấn đề / lỗi đã phát hiện và xử lý trong quá trình tích hợp

| # | Vấn đề phát hiện | Nguyên nhân | Cách đã xử lý |
| --- | --- | --- | --- |
| 1 | Cảnh báo `FutureWarning` của Pandas khi `pd.concat` các bảng có cột toàn `NaN` (`wait_min` của tuyến chỉ tra cứu) | Thay đổi hành vi dtype trong Pandas 2.3+ | Chuyển sang ghép danh sách dict bản ghi sạch trước khi tạo `DataFrame` trong `src/etl/clean_and_load.py`. |
| 2 | `UNIQUE` trên cột nullable (`origin_stop_code`, `dest_stop_code`) không chặn trùng dòng vé `flat` trong SQL | Chuẩn SQL coi `NULL != NULL` trong ràng buộc `UNIQUE` | Bổ sung cột khóa tổng hợp `fare_key` (`route|payment|origin|dest`) và `edge_key` có ràng buộc `UNIQUE`, bảo đảm upsert idempotent 100%. |
| 3 | Trên Windows bật Smart App Control (WDAC), extension biên dịch nhị phân của `sqlalchemy` và `psycopg-binary` có thể bị chặn tải `.pyd` | Chính sách bảo mật Windows đối với file nhị phân chưa ký | Cài SQLAlchemy chế độ thuần Python (`DISABLE_SQLALCHEMY_CEXT=1 --no-binary sqlalchemy`) và tự động nạp `libpq.dll` từ thư mục cài đặt PostgreSQL cục bộ trong `src/db/connection.py` cho Psycopg 3. |
| 4 | Bấm lặp nút `Đã đến nơi` hoặc `Bắt đầu chuyến` trên mạng di động chậm có thể ghi đè mốc thời gian | Chưa kiểm tra trạng thái hiện tại trước khi `UPDATE` | Triển khai idempotency trong `start_trip()` và `complete_trip()`: nếu đã ở trạng thái đích thì giữ nguyên mốc thời gian ban đầu. |
| 5 | Thống kê tính nhầm chuyến chưa ghi tiền thành `0 đ` | Dùng `fillna(0)` cho cột `actual_fare_vnd` | Tách biệt rõ `NULL` (chưa ghi tiền, loại khỏi tổng tiền) và `0` (vé 0 đồng hợp lệ, vẫn đếm và cộng vào tổng). |
| 6 | Nạp danh sách chuyến gây truy vấn N+1 cho `trip_legs` | Truy vấn riêng `trip_legs` cho từng `trip_id` | Gộp truy vấn `trip_legs` theo batch `IN (...)` trong `list_trips()` và `load_user_trips_df()`. |
| 7 | Trên Streamlit `1.68.0`, nút có `help=` (như `Aa Chữ to & Rõ`) bị mất style và `st.segmented_control` dính sát nhau | `stTooltipHoverTarget` bọc thêm `<div>` quanh `<button>`; `ToggleButtonGroup` mặc định `gap: 0` và dùng `data-selected="true"` | Đổi CSS sang descendant selector `div.stButton button` và bổ sung `gap: 10px` + selector `[data-selected="true"]` trong `src/ui/theme.py`. |
| 8 | Sau khi bấm Đăng xuất có thể tự đăng nhập lại từ cookie cũ ở rerun ngay sau đó | Cookie trình duyệt chưa kịp xóa trước lượt render kế tiếp | Đặt `st.session_state["auth_logged_out"] = True` trước khi clear session và gửi lệnh xóa cookie/`localStorage` trong `app.py` và `auth_widget.py`. |
