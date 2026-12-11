# Sài Gòn – Di Chuyển Xanh

Đồ án cuối kỳ môn Lập trình Python của **Hồ Quốc Huy** và **Võ Nguyễn Minh Hoàng**. Ứng dụng web ưu tiên điện thoại dành cho sinh viên TP.HCM tra cứu Metro số 1 & xe buýt, so sánh phương án đa phương thức, ghi nhật ký chuyến đi vào PostgreSQL và gợi ý giờ xuất phát theo hai chế độ **Ngày thường (Trung vị)** và **Hôm nay đi thi (Phân vị 90 – P90)**.

---

## 1. Tính năng chính (M01–M13)

- **🧭 Lập hành trình & bản đồ điện thoại (M04, M05)**: tìm đường đa tiêu chí (Nhanh nhất / Rẻ nhất / Ít chuyển tuyến) bằng UCS/A* từ dữ liệu PostgreSQL, gộp nhãn nếu trùng phương án, hiển thị giờ xuất phát & nút lưu trước bản đồ Folium (phân màu Metro / Xe buýt / Đi bộ).
- **🎯 Gợi ý giờ xuất phát & biểu đồ giải thích (M09, M10)**: dùng Pandas tính trung vị cho *Ngày thường* và P90 cho *Hôm nay đi thi*; xử lý fallback khi thiếu mẫu và giờ lùi sang hôm trước; biểu đồ Plotly **Vì sao chọn giờ này?** lấy từ cùng kết quả tính toán.
- **🚌 Chuyến của tôi & xác thực người dùng (M06, M07, M08)**: đăng nhập phân quyền theo `user_id` (2 tài khoản thử nghiệm `huy` và `hoang` độc lập dữ liệu); nút `Bắt đầu chuyến` / `Đã đến nơi` ở đầu màn hình điện thoại, chống bấm lặp; lưu đầy đủ các chặng; phân biệt rõ vé `0 đ` hợp lệ với chuyến chưa ghi tiền.
- **📊 Dashboard thống kê & Học máy mở rộng (M11)**: tổng hợp bằng SQL/Pandas & Plotly chi phí theo tuần, số chuyến theo tuyến, dự kiến vs thực tế, bộ lọc linh hoạt và đánh giá hồi quy `Ridge` (`scikit-learn`) theo MAE so với baseline trung vị.
- **🔎 Tra cứu mạng lưới (M01, M03)**: kiểm kê nguồn dữ liệu, nhập idempotent 14 ga Metro, 392 cặp giá vé Metro (`cash` & `cashless`), 178 dòng thứ tự trạm 4 tuyến buýt (`153`, `154`, `155`, `156V`) và 67 cạnh đồ thị đa phương thức.

---

## 2. Cài đặt môi trường mới

Yêu cầu **Python 3.11+**.

```powershell
python -m pip install -r requirements.txt
```

> **Lưu ý trên Windows có bật Smart App Control / WDAC:** Nếu `sqlalchemy` gặp lỗi tải extension nhị phân `.pyd`, cài bản thuần Python:
> ```powershell
> $env:DISABLE_SQLALCHEMY_CEXT='1'
> python -m pip install --no-binary sqlalchemy --force-reinstall --no-deps sqlalchemy
> ```

---

## 3. Cấu hình cơ sở dữ liệu (PostgreSQL cục bộ hoặc Neon)

### Cách A: PostgreSQL cục bộ / Neon (Khuyến nghị cho bản nộp)
1. Tạo database PostgreSQL (ví dụ `saigon_green_commute`). Có thể tạo bảng bằng SQLAlchemy tự động hoặc chạy trực tiếp file DDL:
   ```powershell
   psql -U postgres -d saigon_green_commute -f db/schema.sql
   ```
2. Sao chép file cấu hình mẫu:
   - Cục bộ: sao chép `.env.example` thành `.env` và điền `DATABASE_URL`:
     ```env
     DATABASE_URL=postgresql+psycopg://postgres:your_password@localhost:5432/saigon_green_commute
     ```
   - Streamlit Community Cloud + Neon: sao chép `.streamlit/secrets.toml.example` thành `.streamlit/secrets.toml` (hoặc dán vào mục **Secrets** trên Streamlit Cloud) với `DATABASE_URL` của Neon (`?sslmode=require`).

### Cách B: Chạy thử nhanh không cần cài PostgreSQL
Nếu chưa đặt `DATABASE_URL`, ứng dụng tự dùng SQLite cục bộ (`data/local_demo.db`, đã bật `PRAGMA foreign_keys=ON`) với cùng schema SQLAlchemy Core.

---

## 4. Nhập dữ liệu mẫu và chạy ứng dụng

### Bước 1: Kiểm kê nguồn dữ liệu (M01) & nhập dữ liệu mạng lưới (M03)
```powershell
python -m src.data_catalog
python scripts/load_data.py
```

### Bước 2: Khởi tạo 2 tài khoản thử nghiệm & dữ liệu minh họa (M12/M13)
```powershell
python scripts/setup_demo.py
```
Tài khoản thử nghiệm mặc định (có thể đổi trong `.env` / `secrets.toml`):
- `huy` / `huy123` (có sẵn hành trình `Nhà → Trường` với 11 chuyến minh họa cho ví dụ `07:30 → 06:56 / 06:45`, 1 chuyến vé `0 đ` và 1 chuyến chưa ghi tiền)
- `hoang` / `hoang123` (dữ liệu hoàn toàn cô lập với `huy`)

### Bước 3: Chạy ứng dụng web Streamlit
```powershell
python -m streamlit run app.py
```

### Chạy lại CLI định tuyến kế thừa từ Project-CK
```powershell
python demo.py --route-case pilot
python demo.py --criterion fare
python demo.py --inventory
```

---

## 5. Chạy bộ kiểm thử tự động

```powershell
# 15 ca kiểm thử định tuyến & Naive Bayes gốc
python -m unittest -v test_routing

# 8 nhóm kiểm thử tích hợp M01–M12
python -m unittest discover -s tests -v
```

---

## 6. Cấu trúc mã nguồn và tài liệu nộp bài

| Đường dẫn | Nội dung |
| --- | --- |
| `app.py` | Ứng dụng web Streamlit ưu tiên điện thoại (tích hợp toàn bộ trang). |
| `db/schema.sql` | PostgreSQL DDL cho 9 bảng kèm khóa ngoại, khóa duy nhất và `TIMESTAMPTZ`. |
| `src/data_catalog.py` | M01: Kiểm kê nguồn dữ liệu, tọa độ, tuyến–chiều và phạm vi tra cứu/tìm đường. |
| `src/db/` | M02: Kết nối SQLAlchemy Core + Psycopg 3 và định nghĩa schema 9 bảng. |
| `src/etl/clean_and_load.py` | M03: Pipeline Pandas làm sạch và nhập idempotent vào DB. |
| `src/routing.py`, `src/delay.py` | Kế thừa Project-CK: thuật toán UCS/A* và Naive Bayes độ trễ mô phỏng. |
| `src/services/route_planner.py` | M04: Nạp đồ thị từ DB, so sánh 3 tiêu chí, gộp nhãn và xử lý ngoại lệ. |
| `src/services/auth.py` | M06: Xác thực PBKDF2-SHA256, ánh xạ `user_id`, kiểm tra quyền sở hữu. |
| `src/services/trip_manager.py` | M07: Lưu hành trình quen thuộc, CRUD chuyến & chặng, chống bấm lặp. |
| `src/services/departure_advisor.py` | M09: Tính gợi ý giờ xuất phát bằng Pandas (Trung vị / P90 / Fallback). |
| `src/services/ml_predictor.py` | Học máy mở rộng (`scikit-learn` Ridge) đánh giá MAE theo thời gian. |
| `src/services/dashboard_stats.py` | M11: Tổng hợp KPI, chi phí theo tuần, dự kiến vs thực tế bằng Pandas. |
| `src/ui/` | Giao diện M05 (`page_planner.py`, `map_view.py`), M06 (`auth_widget.py`), M08 (`page_my_trips.py`), M10 (`explain_chart.py`), M11 (`page_dashboard.py`), Tra cứu (`page_lookup.py`). |
| `scripts/` | CLI nhập dữ liệu (`load_data.py`) và khởi tạo demo (`setup_demo.py`). |
| `tests/test_all_modules.py` | M12: Bộ kiểm thử tích hợp xuyên suốt M01–M12. |
| `docs/` | Tài liệu nộp bài: `M01_nguon_du_lieu.md`, `M12_kiem_thu_tich_hop.md`, `BAO_CAO.md`, `KICH_BAN_DEMO.md`, `PHAN_CONG.md`. |

Xem thêm [nguồn và giới hạn dữ liệu gốc](data/sample/README.md).

### Bản đồ mạng lưới TP.HCM

Trang **Tra cứu** có bản đồ OpenStreetMap với **176 mã buýt, 341 quan hệ tuyến** và hai chiều Metro số 1. Có thể chọn tuyến và biến thể, xem tọa độ và thứ tự trạm hoặc bật lớp tổng quan. Dữ liệu có sẵn trong `data/osm/`; xem [nguồn, cách lọc và giấy phép](data/osm/README.md).

Trang **Lập hành trình** vẽ nét liền theo hình học tuyến OSM khi ghép được chặng với đường chạy. Nét đứt là đoạn nối trạm minh họa khi hình học chưa khớp hoặc chưa có lối đi bộ. Tính thời gian, giá vé và tìm đường vẫn dựa trên đồ thị đang nạp trong cơ sở dữ liệu.

---

## 7. Ghi nhận kế thừa

Mã định tuyến (`src/routing.py`), Naive Bayes (`src/delay.py`), các ca kiểm thử định tuyến (`test_routing.py`) và bộ dữ liệu nền (`data/sample/`) được kế thừa từ Chức năng 1 của đồ án AI Nhóm 24 (Phạm Đỗ Nhật Tâm phụ trách). Phần quy trình nhập dữ liệu Pandas, schema PostgreSQL/SQLAlchemy Core/Psycopg 3, xác thực, ứng dụng web Streamlit ưu tiên điện thoại, bản đồ Folium, gợi ý giờ xuất phát, biểu đồ Plotly, Dashboard và kiểm thử tích hợp được Huy và Hoàng phát triển mới cho đồ án cuối kỳ môn Python.
