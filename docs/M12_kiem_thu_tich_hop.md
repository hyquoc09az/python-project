# M12. Tích hợp và kiểm thử luồng chính

## 1. Kịch bản kiểm thử xuyên suốt (End-to-End)

Bộ kiểm thử tự động nằm tại:
- `test_routing.py` (15 ca kiểm thử thuật toán UCS/A*, vé, chuyển tuyến, Naive Bayes kế thừa từ Project-CK).
- `tests/test_all_modules.py` (8 nhóm ca kiểm thử bao phủ M01–M12).

### Luồng chính đã kiểm tra
1. **Kiểm kê nguồn (M01)**: xác minh 14 ga Metro, 178 dòng thứ tự trạm buýt, 36 đỉnh & 67 cạnh đa phương thức, bảng vé 14×14 tiền mặt và không tiền mặt (`issues = 0`).
2. **Schema & ràng buộc (M02)**: kiểm tra chặn trùng khóa chính/khóa duy nhất (`IntegrityError`), chặn khóa ngoại tham chiếu sai và chuẩn hóa múi giờ `Asia/Ho_Chi_Minh (+07:00)`.
3. **Làm sạch & nhập dữ liệu (M03)**: kiểm tra Pandas ETL nhập đủ 14 ga Metro, 178 dòng thứ tự trạm buýt, 67 cạnh, 392 dòng vé Metro + vé đồng giá buýt; chạy lại lần 2 giữ nguyên số bản ghi (idempotent).
4. **Tìm đường đa tiêu chí (M04)**: chạy lại ca đối chiếu `B154_BINH_KHANH → B156V_GA_HOA_HUNG` (52,16 phút, 17.000đ, 2 lần chuyển), so sánh vé tiền mặt vs không tiền mặt (chênh 1.000đ), kiểm tra gộp nhãn, thiếu bảng vé và trạm cô lập không có đường nối.
5. **Bản đồ Folium & giao diện (M05)**: dựng bản đồ đầy đủ nền OpenStreetMap, màu riêng cho Metro / Xe buýt / Đi bộ và các điểm dừng.
6. **Xác thực & cô lập người dùng (M06)**: hai tài khoản `huy` và `hoang` không thể đọc, sửa, bắt đầu hay xóa chuyến của nhau (`PermissionError`); đăng nhập lại vẫn tìm được chuyến đang đi.
7. **Quản lý chuyến & thao tác lặp (M07–M08)**: chuyển trạng thái `Dự kiến → Đang đi → Đã đến`, bấm lặp `Bắt đầu chuyến` và `Đã đến nơi` giữ nguyên dấu thời gian gốc; xóa chuyến xóa luôn các chặng trong `trip_legs`; phân biệt hiển thị vé `0 đ (Miễn phí / 0 đồng)` với `Chưa ghi tiền`.
8. **Gợi ý giờ xuất phát & biểu đồ Plotly (M09–M10)**:
   - Ca chuẩn: cần có mặt `07:30`, trung vị `34` phút → `06:56`; `P90 = 45` phút → `06:45` (dự phòng `+11` phút).
   - Ca lùi sang ngày hôm trước: cần có mặt `00:10`, ước tính `30` phút → `23:40` ngày hôm trước (`crossed_previous_day = True`).
   - Ca thiếu mẫu (`n < ngưỡng`): fallback về ước tính từ đồ thị kèm số quan sát.
   - Biểu đồ Plotly nhận trực tiếp kết quả tính toán từ M09 nên tiêu đề và các đường mốc khớp tuyệt đối.
9. **Dashboard thống kê & Học máy mở rộng (M11)**: chỉ tính thời lượng từ chuyến `completed`, tổng tiền chỉ tính từ chuyến đã nhập tiền (tính hợp lệ vé `0` đồng), cập nhật ngay sau thêm/sửa/xóa; đánh giá hồi quy `Ridge` (MAE) so với baseline trung vị theo thứ tự thời gian.

## 2. Phân biệt dữ liệu minh họa và nhật ký thực tế

- Mọi bản ghi mẫu khởi tạo từ `scripts/setup_demo.py` đều có cột `data_source = 'demo_sample'`.
- Mọi chuyến người dùng lưu từ giao diện `Lập hành trình` hoặc `Chuyến của tôi` đều có `data_source = 'real'`.
- Trên Dashboard và trang Lập hành trình, người dùng có thể lọc riêng **Chỉ nhật ký thực tế** hoặc xem kèm **Dữ liệu minh họa**.
- Mô hình độ trễ Naive Bayes luôn hiển thị nhãn **Dữ liệu mô phỏng** khi bật.

## 3. Danh sách vấn đề / lỗi đã phát hiện và xử lý trong quá trình tích hợp

| # | Vấn đề phát hiện | Nguyên nhân | Cách đã xử lý |
| --- | --- | --- | --- |
| 1 | Cảnh báo `FutureWarning` của Pandas khi `pd.concat` các bảng có cột toàn `NaN` (`wait_min` của tuyến chỉ tra cứu) | Thay đổi hành vi dtype trong Pandas 2.3+ | Chuyển sang ghép danh sách dict bản ghi sạch trước khi tạo `DataFrame` trong `src/etl/clean_and_load.py`. |
| 2 | `UNIQUE` trên cột nullable (`origin_stop_code`, `dest_stop_code`) không chặn trùng dòng vé `flat` trong SQL | Chuẩn SQL coi `NULL != NULL` trong ràng buộc `UNIQUE` | Bổ sung cột khóa tổng hợp `fare_key` (`route|payment|origin|dest`) và `edge_key` có ràng buộc `UNIQUE`, bảo đảm upsert idempotent 100%. |
| 3 | Trên Windows bật Smart App Control (WDAC), extension biên dịch nhị phân của `sqlalchemy` và `psycopg-binary` có thể bị chặn tải `.pyd` | Chính sách bảo mật Windows đối với file nhị phân chưa ký | Cài SQLAlchemy chế độ thuần Python (`DISABLE_SQLALCHEMY_CEXT=1 --no-binary sqlalchemy`) và tự động nạp `libpq.dll` từ thư mục cài đặt PostgreSQL cục bộ trong `src/db/connection.py` cho Psycopg 3. |
| 4 | Bấm lặp nút `Đã đến nơi` hoặc `Bắt đầu chuyến` trên mạng di động chậm có thể ghi đè mốc thời gian | Chưa kiểm tra trạng thái hiện tại trước khi `UPDATE` | Triển khai idempotency trong `start_trip()` và `complete_trip()`: nếu đã ở trạng thái đích thì giữ nguyên mốc thời gian ban đầu. |
| 5 | Thống kê tính nhầm chuyến chưa ghi tiền thành `0 đ` | Dùng `fillna(0)` cho cột `actual_fare_vnd` | Tách biệt rõ `NULL` (chưa ghi tiền, loại khỏi tổng tiền) và `0` (vé 0 đồng hợp lệ, vẫn đếm và cộng vào tổng). |
