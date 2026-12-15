# Sài Gòn – Di Chuyển Xanh

Đồ án cuối kỳ môn Lập trình Python của **Hồ Quốc Huy** và **Võ Nguyễn Minh Hoàng**. Ứng dụng web Streamlit **ưu tiên điện thoại & thân thiện đa thế hệ** dành cho người dùng và sinh viên TP.HCM tra cứu Metro số 1 & xe buýt, tìm đường đa phương thức theo **Địa chỉ tiếng Việt / GPS** hoặc **Ga và trạm quen thuộc**, ghi nhận nhật ký chuyến đi vào PostgreSQL (11 bảng) và gợi ý giờ xuất phát theo hai chế độ **Ngày thường (Trung vị)** và **Đi sớm cho chắc / Hôm nay đi thi (Phân vị 90 – P90)**.

---

## 1. Tính năng chính (M01–M13)

- **🧭 Tìm đường đa phương thức (M04, M05)**:
  - **Theo Địa chỉ (`address_planner.py`, `city_planner.py`)**: tìm kiếm tiếng Việt qua Photon (`lang=default` + `bbox` TP.HCM) kết hợp 14 ga Metro số 1, 14 địa danh TP.HCM phổ biến và 4.347 trạm buýt đang khai thác; tích hợp nút **`📍 Vị trí hiện tại`** (GPS + reverse geocode), chấm chọn trực tiếp trên bản đồ Folium (`city_map`), chỉ đường đi bộ qua OSRM (`routed-foot`) hoặc bản trích OSM cục bộ (`walk_sample.geojson`), kiểm tra giờ xuất bến thực tế (`departures.csv`, `metro_service.csv`) và so sánh tối đa 4 tiêu chí (*Nhanh nhất · Tiết kiệm nhất · Ít chuyển tuyến · Ít đi bộ nhất*).
  - **Theo Ga và trạm quen thuộc (`page_planner.py`, `route_planner.py`)**: thuật toán UCS/A* từ dữ liệu PostgreSQL (Nhanh nhất / Rẻ nhất / Ít chuyển tuyến), gộp nhãn khi các tiêu chí trùng phương án, hiển thị giờ xuất phát & nút lưu trước bản đồ Folium.
  - **Quản lý địa điểm & hành trình quen thuộc (`user_places.py`)**: lưu *Địa điểm quen thuộc* (`favorite_places`), *Lịch sử tìm kiếm* (`search_history`) và *Hành trình quen thuộc* (`saved_routes`, hỗ trợ cả bản ghi chế độ Địa chỉ với metadata `ADDR:`).
- **🎯 Gợi ý giờ xuất phát & biểu đồ giải thích (M09, M10)**: dùng Pandas tính trung vị cho *Ngày thường* và P90 cho *Đi sớm cho chắc / Hôm nay đi thi*; xử lý fallback khi thiếu mẫu và giờ lùi sang hôm trước; biểu đồ Plotly **Vì sao chọn giờ này?** lấy từ cùng kết quả tính toán kèm thẻ gợi ý kết hợp hồi quy `Ridge`.
- **🚌 Chuyến của tôi & xác thực người dùng (M06, M07, M08)**:
  - Xác thực PBKDF2-HMAC-SHA256 phân quyền theo `user_id` (2 tài khoản thử nghiệm `huy` và `hoang` cô lập dữ liệu hoàn toàn, cho phép tự tạo tài khoản mới và giữ phiên đăng nhập **30 ngày** qua cookie + `localStorage`).
  - Vòng đời `Dự kiến → Đang đi → Đã đến`: nút `Bắt đầu chuyến` / `Đã đến nơi` / `Hủy chuyến đang đi` ở đầu màn hình, chống bấm lặp, xác nhận khi chốt chuyến `< 2 phút`, hướng dẫn chi tiết từng chặng & bản đồ ngay trong *Chuyến của tôi*, đọc chỉ dẫn giọng nói tiếng Việt (`vi-VN`), gửi người thân, phân trang 6 chuyến/trang, tìm kiếm & lọc nâng cao, và phân biệt rõ vé `0 đ` hợp lệ với chuyến chưa ghi tiền (`NULL`).
- **📊 Dashboard thống kê & Học máy mở rộng (M11)**: giao diện thẻ **Đồng Xanh Minh Bạch (Harvest Daylight)** với 4 thẻ KPI phân màu, 3 thẻ insight (tuyến hay trễ, khung giờ nhanh nhất, so sánh tháng), lưới biểu đồ Plotly (chi phí theo tuần, số chuyến theo tuyến, dự kiến vs thực tế), khối kiểm chứng giờ xuất phát, mặc định lọc **Chỉ nhật ký của tôi (Thực tế)** kèm nút xem thử dữ liệu mẫu, và đánh giá hồi quy `Ridge` (`scikit-learn`) theo MAE so với baseline trung vị.
- **🔎 Tra cứu tuyến & mạng lưới (M01, M03)**: bản đồ OpenStreetMap tra cứu **176 mã buýt (341 quan hệ tuyến)** & 2 chiều Metro số 1 (hỗ trợ phân trang nhóm 25 tuyến khi xem tổng quan) cùng dữ liệu PostgreSQL đã nạp idempotent gồm 14 ga Metro, 392 cặp giá vé Metro (`cash` & `cashless`), 178 dòng thứ tự trạm 4 tuyến buýt (`153`, `154`, `155`, `156V`) và 67 cạnh đồ thị đa phương thức.
- **🌾 Giao diện phổ thông & đa thế hệ (`theme.py`, `app.py`)**: bảng màu *Đồng Xanh Minh Bạch (Harvest Daylight)* chuẩn WCAG 2.2 với 3 chế độ (`🌾 Đồng Xanh (Sáng)`, `🌙 Tối Dịu Mắt`, `🔆 Chữ Lớn & Rõ`), thanh điều hướng 2 dải liền khối ở đỉnh trang kèm nút bật nhanh **`Aa Chữ to & Rõ`**, và hệ thống pop-up thông báo thao tác (`st.dialog` / `st.toast`).

---

## 2. Cài đặt môi trường mới

Yêu cầu **Python 3.11+** và **Streamlit >= 1.55.0** (đã xác minh ổn định trên `1.68.0`).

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
1. Tạo database PostgreSQL (ví dụ `saigon_green_commute`). Có thể tạo bảng bằng SQLAlchemy tự động hoặc chạy trực tiếp file DDL (11 bảng):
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
Nếu chưa đặt `DATABASE_URL`, ứng dụng tự dùng SQLite cục bộ (`data/local_demo.db`, đã bật `PRAGMA foreign_keys=ON`) với cùng schema SQLAlchemy Core 11 bảng.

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

# 56 ca kiểm thử tích hợp, giao diện AppTest, tìm đường theo địa chỉ & lịch vận hành
python -m unittest discover -s tests -p "test_*.py" -v
```

*(Nếu chạy trong môi trường không có PostgreSQL cục bộ, có thể đặt `$env:DATABASE_URL='sqlite:///data/local_demo.db'` trước khi chạy test.)*

---

## 6. Cấu trúc mã nguồn và tài liệu nộp bài

| Đường dẫn | Nội dung |
| --- | --- |
| `app.py` | Ứng dụng web Streamlit ưu tiên điện thoại (navbar 2 dải liền khối, điều hướng 4 trang). |
| `.streamlit/config.toml` | Cấu hình theme Harvest Daylight cho Streamlit. |
| `db/schema.sql` | PostgreSQL DDL cho **11 bảng** (`routes`, `stops`, `route_stops`, `route_edges`, `fares`, `users`, `saved_routes`, `trips`, `trip_legs`, `favorite_places`, `search_history`) kèm khóa ngoại, khóa duy nhất và `TIMESTAMPTZ`. |
| `src/data_catalog.py` | M01: Kiểm kê nguồn dữ liệu, tọa độ, tuyến–chiều và phạm vi tra cứu/tìm đường. |
| `src/db/` | M02: Kết nối SQLAlchemy Core + Psycopg 3 (`connection.py`) và định nghĩa schema 11 bảng (`schema.py`). |
| `src/etl/clean_and_load.py` | M03: Pipeline Pandas làm sạch và nhập idempotent vào DB. |
| `src/routing.py`, `src/delay.py` | Kế thừa Project-CK: thuật toán UCS/A* và Naive Bayes độ trễ mô phỏng. |
| `src/services/route_planner.py` | M04: Nạp đồ thị từ DB, so sánh 3 tiêu chí, gộp nhãn và xử lý ngoại lệ. |
| `src/services/city_planner.py`, `walking.py`, `service_hours.py`, `local_walk.py`, `osm_network.py` | Định tuyến theo địa chỉ & GPS trên mạng lưới TP.HCM (4.347 trạm đang khai thác, 115+ mã buýt có lịch chạy, Metro 1, OSRM / trích đoạn OSM đi bộ). |
| `src/services/auth.py` | M06: Xác thực PBKDF2-SHA256, token giữ đăng nhập 30 ngày (HMAC-SHA256), ánh xạ `user_id`, kiểm tra quyền sở hữu. |
| `src/services/trip_manager.py`, `user_places.py` | M07: Lưu hành trình quen thuộc (`ADDR:` cho địa chỉ), CRUD chuyến & chặng (`GEO:lat,lon`), hủy chuyến đang đi, đi lại chuyến, địa điểm yêu thích và lịch sử tìm kiếm. |
| `src/services/departure_advisor.py` | M09: Tính gợi ý giờ xuất phát bằng Pandas (Trung vị / P90 / Fallback). |
| `src/services/ml_predictor.py` | Học máy mở rộng (`scikit-learn` Ridge) dự đoán thời lượng & đánh giá MAE theo thời gian. |
| `src/services/dashboard_stats.py` | M11: Tổng hợp KPI, insight, chi phí theo tuần, dự kiến vs thực tế bằng Pandas. |
| `src/ui/` | Giao diện M05 (`page_planner.py`, `address_planner.py`, `place_search.py`, `searchable_select.py`, `itinerary.py`, `map_view.py`), M06 (`auth_widget.py`), M08 (`page_my_trips.py`), M10 (`explain_chart.py`), M11 (`page_dashboard.py`), Tra cứu (`page_lookup.py`) và hệ thống theme (`theme.py`). |
| `scripts/` | CLI nhập dữ liệu (`load_data.py`), thu thập lối đi (`collect_walk_network.py`) và khởi tạo demo (`setup_demo.py`). |
| `tests/` | M12: 56 ca kiểm thử thuộc 4 tệp: `test_all_modules.py` (10), `test_city_planner.py` (10), `test_improvements.py` (19) và `test_ui_app.py` (17). |
| `docs/` | Tài liệu nộp bài: `M01_nguon_du_lieu.md`, `M12_kiem_thu_tich_hop.md`, `BAN_DO.md`, `BAO_CAO.md`, `KICH_BAN_DEMO.md`, `PHAN_CONG.md`. |
| `Doc/` | Tài liệu định dạng Word: `Ý tưởng.docx`, `Tiến độ công việc.docx`. |

Xem thêm [nguồn và giới hạn dữ liệu gốc](data/sample/README.md).

### Bản đồ và tìm đường theo địa chỉ

Đăng nhập rồi chọn **Tìm đường → Địa chỉ**. Nhập địa chỉ, địa danh TP.HCM, tên ga Metro, tọa độ theo thứ tự vĩ độ, kinh độ, bấm **`📍 Vị trí hiện tại`** (GPS) hoặc chạm trực tiếp bản đồ để đặt điểm. Bỏ trống đích để tìm đường đi bộ đến trạm. Khi có đích, ứng dụng tìm trạm phù hợp ở hai đầu, cho phép đổi trạm xuất phát, so sánh 4 phương án (*Nhanh nhất · Tiết kiệm nhất · Ít chuyển tuyến · Ít đi bộ nhất*) và lưu chuyến kèm các chặng hoặc lưu thành *Hành trình quen thuộc*. Chọn **Ga và trạm quen thuộc → Đến trước** để xem gợi ý từ nhật ký và chế độ **Đi sớm cho chắc**.

- **Đi ngay** dùng giờ TP.HCM thời gian thực. **Xuất phát lúc** và **Đến trước** cho phép chọn ngày giờ. Mỗi chặng được kiểm tra lại khi lên xe, kể cả sau khi đi bộ và chuyển tuyến. Thời gian chờ, đi xe và giờ đến trạm đều là ước tính.
- **Thử không cần API** bằng cách tắt tìm trực tuyến, chọn 08:00 một ngày tới rồi nhập `10.7860641, 106.6933006` và bỏ trống điểm đến. Bản trích OSM cục bộ có lối đi qua Điện Biên Phủ và Phạm Ngọc Thạch. Thử tiếp từ `10.7603, 106.6823` đến `10.7706, 106.69738`, rồi đổi giờ sang 00:10. Bản đồ nền và thư viện hiển thị trên trình duyệt vẫn cần Internet.
- **Giới hạn**. Mạng mở rộng đọc trực tiếp các tệp trong `data/hcm_transit`. Mã tuyến trong danh mục có thể đã thay đổi. Chỉ những tuyến khớp được khung chạy mới được đưa vào tìm đường. Dữ liệu không bảo đảm bao phủ mọi tuyến còn hoạt động hay giá vé hiện tại. Xem [nguồn, thuật toán và cấu hình](docs/BAN_DO.md).

### Bản đồ mạng lưới TP.HCM

Trang **Tra cứu tuyến** có bản đồ OpenStreetMap với **176 mã buýt, 341 quan hệ tuyến** và hai chiều Metro số 1. Có thể chọn tuyến bằng ô tìm nhanh (`searchable_select`), xem biến thể, tọa độ và thứ tự trạm hoặc bật chế độ xem tổng quan chia nhóm 25 tuyến/lần để đảm bảo mượt trên điện thoại. Dữ liệu có sẵn trong `data/osm/`; xem [nguồn, cách lọc và giấy phép](data/osm/README.md).

Trang **Tìm đường** vẽ nét liền theo hình học tuyến OSM khi ghép được chặng với đường chạy. Nét đứt là đoạn nối trạm minh họa khi hình học chưa khớp hoặc chưa có lối đi bộ. Chế độ **Ga và trạm quen thuộc** tiếp tục sử dụng đồ thị trong cơ sở dữ liệu để so sánh thời gian, giá vé và số lần chuyển tuyến.

---

## 7. Ghi nhận kế thừa

Mã định tuyến (`src/routing.py`), Naive Bayes (`src/delay.py`), các ca kiểm thử định tuyến (`test_routing.py`) và bộ dữ liệu nền (`data/sample/`) được kế thừa từ Chức năng 1 của đồ án AI Nhóm 24 (Phạm Đỗ Nhật Tâm phụ trách). Phần quy trình nhập dữ liệu Pandas, schema PostgreSQL 11 bảng (SQLAlchemy Core/Psycopg 3), xác thực giữ phiên 30 ngày, tìm đường địa chỉ & bản đồ GPS, giao diện Streamlit Đồng Xanh Minh Bạch thân thiện đa thế hệ, bản đồ Folium, gợi ý giờ xuất phát, biểu đồ Plotly, Dashboard, Học máy Ridge và bộ kiểm thử tích hợp/AppTest được Huy và Hoàng phát triển mới cho đồ án cuối kỳ môn Python.
