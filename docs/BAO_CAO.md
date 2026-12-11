# BÁO CÁO ĐỒ ÁN CUỐI KỲ MÔN PYTHON
## Sài Gòn – Di Chuyển Xanh

**Thành viên thực hiện:** Hồ Quốc Huy & Võ Nguyễn Minh Hoàng  
**Công nghệ:** Python, Streamlit, Pandas, Folium, Plotly, PostgreSQL, SQLAlchemy Core, Psycopg 3, scikit-learn

---

## 1. Bài toán và mục tiêu
Sinh viên TP.HCM đi học bằng xe buýt và Metro số 1 thường đối mặt với sự biến động thời gian chờ xe và chuyển tuyến, dẫn đến khó xác định giờ rời nhà hợp lý. **Sài Gòn – Di Chuyển Xanh** là ứng dụng web ưu tiên điện thoại giúp sinh viên:
1. Tra cứu mạng lưới tuyến, thứ tự trạm và so sánh phương án đa phương thức (Đi bộ – Xe buýt – Metro).
2. Ghi nhận nhật ký chuyến đi thực tế một chạm trên điện thoại (`Bắt đầu chuyến` → `Đã đến nơi`) lưu trực tiếp vào PostgreSQL.
3. Gợi ý **giờ nên xuất phát** theo hai chế độ **Ngày thường (Trung vị)** và **Hôm nay đi thi (Phân vị 90 – P90)** kèm biểu đồ giải thích trực quan **Vì sao chọn giờ này?**.
4. Theo dõi chi phí theo tuần, số chuyến theo tuyến và chênh lệch thời gian dự kiến – thực tế trên Dashboard.

## 2. Phân định rõ phần kế thừa và phần phát triển mới

### 2.1. Phần kế thừa từ Project-CK (Đồ án AI Nhóm 24 – Chức năng 1, Phạm Đỗ Nhật Tâm)
- Thuật toán định tuyến cốt lõi UCS/A* trong `src/routing.py`.
- Mô hình phân loại độ trễ Naive Bayes trên tập mô phỏng trong `src/delay.py`.
- Bộ kiểm thử định tuyến gốc `test_routing.py` và CLI minh họa `demo.py` / `src/route_demo.py`.
- Bộ snapshot dữ liệu nền trong `data/sample/` (14 ga Metro, bảng vé QĐ 5327/QĐ-UBND, 178 dòng thứ tự trạm buýt, đồ thị đa phương thức mẫu và tập trễ mô phỏng).

### 2.2. Phần nhóm phát triển mới cho đồ án cuối kỳ môn Python
- **M01 – Kiểm kê nguồn dữ liệu & phạm vi (`src/data_catalog.py`, `docs/M01_nguon_du_lieu.md`)**: kiểm tra tự động tọa độ, tuyến–chiều, điểm nối buýt–Metro, tách rõ dữ liệu đủ tìm đường vs chỉ tra cứu vs mô phỏng.
- **M02 – Schema & kết nối PostgreSQL (`src/db/schema.py`, `src/db/connection.py`, `db/schema.sql`)**: 9 bảng quan hệ với SQLAlchemy Core + Psycopg 3, khóa ngoại, khóa duy nhất, `CHECK` constraints và chuẩn múi giờ `Asia/Ho_Chi_Minh`.
- **M03 – Pipeline làm sạch & nhập dữ liệu (`src/etl/clean_and_load.py`, `scripts/load_data.py`)**: dùng Pandas chuẩn hóa mã tuyến, tên trạm, chuyển ma trận vé 14×14 (`cash`/`cashless`) thành 392 bản ghi OD, nạp idempotent giữ nguyên số bản ghi khi chạy lại.
- **M04 – Bộ lập lộ trình đa tiêu chí từ DB (`src/services/route_planner.py`)**: chuyển dữ liệu PostgreSQL sang đồ thị cho UCS/A*, gộp nhãn khi các tiêu chí trùng phương án, gom chặng gọn cho giao diện, xử lý thiếu bảng vé và ngắt kết nối.
- **M05 – Trang Lập hành trình & bản đồ Folium (`src/ui/page_planner.py`, `src/ui/map_view.py`)**: bố cục một cột ưu tiên điện thoại, đặt thẻ giờ xuất phát và nút lưu trước bản đồ, bản đồ Folium phân màu Metro / Buýt / Đi bộ.
- **M06 – Xác thực & cô lập dữ liệu (`src/services/auth.py`, `src/ui/auth_widget.py`)**: băm mật khẩu PBKDF2-HMAC-SHA256, ánh xạ `user_id`, kiểm tra quyền sở hữu trên mọi thao tác đọc/sửa/xóa.
- **M07 & M08 – Quản lý chuyến & trang Chuyến của tôi (`src/services/trip_manager.py`, `src/ui/page_my_trips.py`)**: lưu hành trình quen thuộc, CRUD chuyến và chặng, vòng đời `Dự kiến → Đang đi → Đã đến` chống bấm lặp, phân biệt vé `0 đ` và chưa ghi tiền.
- **M09 & M10 – Gợi ý giờ xuất phát, ML mở rộng & biểu đồ Plotly (`src/services/departure_advisor.py`, `src/services/ml_predictor.py`, `src/ui/explain_chart.py`)**: tính trung vị / P90 theo hành trình, loại ngày và khung giờ; xử lý lùi sang ngày hôm trước và fallback khi thiếu mẫu; mở rộng hồi quy `Ridge` (`scikit-learn`) đánh giá MAE theo thời gian so với baseline trung vị; biểu đồ Plotly giải thích từ cùng nguồn dữ liệu.
- **M11 – Dashboard thống kê (`src/services/dashboard_stats.py`, `src/ui/page_dashboard.py`)**: tổng hợp Pandas + Plotly chi phí theo tuần, số chuyến theo tuyến, dự kiến vs thực tế, bộ lọc linh hoạt.
- **M12 & M13 – Tích hợp, kiểm thử & đóng gói (`app.py`, `scripts/setup_demo.py`, `tests/test_all_modules.py`, tài liệu & README)**.

## 3. Kiến trúc dữ liệu và luồng xử lý
```
CSV / JSON / GeoJSON (data/sample/)
        │
        ▼ [M03: Pandas chuẩn hóa & kiểm tra lỗi]
PostgreSQL (SQLAlchemy Core + Psycopg 3: 9 bảng)
        │
        ├──► [M04: UCS/A* đa tiêu chí] ──► [M05: Lập hành trình + Folium]
        ├──► [M06/M07: Auth + Trip CRUD] ─► [M08: Chuyến của tôi]
        └──► [M09/M11: Pandas + scikit-learn] ─► [M10/M11: Plotly Giải thích & Dashboard]
```

## 4. Kết quả kiểm thử
- `python -m unittest -v test_routing`: **15/15** ca đạt.
- `python -m unittest discover -s tests -v`: **8/8** nhóm kiểm thử tích hợp M01–M12 đạt.
- Đã kiểm chứng ví dụ chuẩn: giờ cần có mặt `07:30`, trung vị `34` phút → gợi ý `06:56`; P90 `45` phút → gợi ý `06:45` (dự phòng `+11` phút).

## 5. Hạn chế và hướng phát triển
- Thời gian chạy giữa các ga và cạnh đi bộ trong bản demo hiện dựa trên snapshot ước tính từ Project-CK; cần tiếp tục thu thập thêm nhật ký thực tế của sinh viên để thay thế dần ước tính đồ thị.
- Chưa kết nối API thời gian thực vị trí xe buýt (GTFS-RT); có thể mở rộng khi có nguồn dữ liệu mở chính thức.
