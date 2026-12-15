# KỊCH BẢN DEMO & DÀN Ý SLIDE THUYẾT TRÌNH (M13)

## Phần A: Kịch bản demo trực tiếp (7–8 phút)

### Chuẩn bị trước buổi demo
```powershell
python scripts/setup_demo.py
python -m streamlit run app.py
```
Mở trên laptop (chế độ Responsive Mobile 390×844 hoặc màn hình rộng) hay điện thoại cùng mạng LAN.

### Các cảnh demo lần lượt
1. **Cảnh 1 – Đăng nhập, giữ phiên & giao diện Đồng Xanh Minh Bạch (Hoàng, 1 phút)**
   - Giới thiệu màn hình đăng nhập căn giữa, hỗ trợ tài khoản thử nghiệm & quên mã PIN. Đăng nhập `huy` / `huy123`.
   - Giới thiệu thanh điều hướng 2 dải liền khối ở đỉnh trang: *🧭 Tìm đường · 🚌 Chuyến của tôi · 📊 Thống kê · 🔎 Tra cứu tuyến* cùng nút bật nhanh **`Aa Chữ to & Rõ`** và chuyển đổi 3 chế độ theme (*Đồng Xanh · Tối Dịu Mắt · Chữ Lớn & Rõ*).
2. **Cảnh 2 – Tìm đường "Đi học đúng giờ" & Địa chỉ TP.HCM (Huy, 2 phút)**
   - Trên chế độ **Địa chỉ**: minh họa tìm địa danh / địa chỉ tiếng Việt, nút **`📍 Vị trí hiện tại`** (GPS) hoặc chấm chọn trực tiếp trên bản đồ tổng quan, xem 4 phương án tối ưu (*Nhanh nhất · Tiết kiệm nhất · Ít chuyển tuyến · Ít đi bộ nhất*) và lưu vào *Hành trình quen thuộc*.
   - Chuyển sang **Ga và trạm quen thuộc**, chọn `⭐ Nhà → Trường (Bình An → Bến Thành)`, giờ cần có mặt `07:30` (chọn **Đến trước**).
   - Chế độ **Ngày thường**: hiển thị ngay giờ xuất phát **06:56** (trung vị `34` phút, `n=11`), chi phí `11.000 đ`, `1` lần chuyển tuyến.
   - Chuyển sang **Đi sớm cho chắc (khám bệnh / hẹn quan trọng)**: giờ xuất phát đổi ngay thành **06:45** (`P90 = 45` phút, dự phòng `+11` phút).
   - Mở **Vì sao chọn giờ này?** để xem biểu đồ Plotly từng chuyến và vùng dự phòng Vàng Lúa Chín; xem bản đồ Folium (Cam Đất `#C2410C` cho Metro, Xanh Tin Cậy `#0058B3` cho Buýt, Xám Rêu `#435247` nét đứt cho Đi bộ, nút GPS `44px`) và thanh đọc giọng nói tiếng Việt / gửi người thân.
   - Bấm **💾 Lưu chuyến dự kiến** → hiển thị pop-up thông báo kèm nút mở ngay *Chuyến của tôi*.
3. **Cảnh 3 – Ghi nhận chuyến thực tế trên điện thoại (Hoàng, 2 phút)**
   - Chuyển sang tab **🚌 Chuyến của tôi** → thấy ngay thẻ chuyến dự kiến ở đầu màn hình.
   - Bấm **▶️ Bắt đầu chuyến ngay** → lưu mốc thời gian vào PostgreSQL, hiện dải Vàng Chỉ Dẫn + stepper các chặng + hướng dẫn chi tiết từng chặng & bản đồ.
   - Tải lại trang (F5) → chứng minh ứng dụng tự giữ đăng nhập (30 ngày) và nhận diện đúng chuyến đang đi.
   - Minh họa nút **❌ Hủy chuyến đang đi** (nếu lỡ bấm nhầm) hoặc bấm **✅ Đã đến nơi** (có hộp thoại xác nhận nếu `< 2 phút`), nhập tiền thực trả (hoặc thử 1 chuyến vé `0 đ` và 1 chuyến để trống chưa ghi tiền).
   - Mở tab **📜 Nhật ký chuyến**: minh họa ô tìm kiếm, lọc trạng thái, checkbox `Hiện chuyến mẫu` và phân trang 6 chuyến/trang.
4. **Cảnh 4 – Dashboard thống kê & Học máy mở rộng (Hoàng & Huy, 1.5 phút)**
   - Mở tab **📊 Thống kê**: mặc định lọc `Chỉ nhật ký của tôi (Thực tế)` (bấm **`👁️ Xem thử với dữ liệu mẫu minh họa`** nếu muốn xem ngay trên tài khoản mới hoặc chuyển sang `Tất cả`).
   - Xem 4 thẻ KPI phân màu, 3 thẻ insight, biểu đồ chi phí theo tuần, số chuyến theo tuyến, Dự kiến vs Thực tế và khối **Kiểm chứng: Vì sao chọn giờ xuất phát này?**.
   - Mở expander **🔧 Thông tin kỹ thuật** xem đánh giá mô hình hồi quy `Ridge` (`scikit-learn`) so với baseline trung vị theo MAE.
5. **Cảnh 5 – Tra cứu 176 tuyến buýt OSM & Cô lập tài khoản thứ 2 (Huy, 1 phút)**
   - Mở **🔎 Tra cứu tuyến**, chọn nhanh tuyến `153` bằng `searchable_select` để xem lộ trình và bảng trạm trên bản đồ OpenStreetMap (hỗ trợ xem nhiều tuyến phân nhóm 25 tuyến/nhóm), mở expander dữ liệu trong CSDL xem 178 lượt trạm & 14 ga Metro.
   - Bấm **Đăng xuất**, đăng nhập `hoang` / `hoang123` → chỉ thấy hành trình `Bình Khánh → Ga Hòa Hưng` của Hoàng, hoàn toàn cô lập với nhật ký của Huy.

---

## Phần B: Dàn ý Slide thuyết trình (10 slide)

1. **Slide 1 – Trang bìa**: *Sài Gòn – Di Chuyển Xanh* · Ứng dụng tra cứu GTCC, tìm đường đa phương thức & gợi ý giờ xuất phát tại TP.HCM · Nhóm Hồ Quốc Huy & Võ Nguyễn Minh Hoàng.
2. **Slide 2 – Bài toán thực tế**: Vì sao người đi xe buýt/Metro hay đi trễ dù biết thời gian ước tính? (biến động chờ xe, chuyển tuyến, nhu cầu giao diện rõ ràng cho cả sinh viên lẫn người lớn tuổi).
3. **Slide 3 – Phạm vi dữ liệu & M01**: Dữ liệu nền `Project-CK` (14 ga Metro, bảng vé QĐ 5327/QĐ-UBND, 178 dòng thứ tự trạm 4 tuyến buýt) + mạng lưới mở rộng TP.HCM (`data/hcm_transit/` 4.347 trạm đang khai thác, `data/osm/` 176 mã buýt / 341 quan hệ tuyến).
4. **Slide 4 – Kiến trúc công nghệ & PostgreSQL (M02–M03)**: Python, Streamlit (`1.68.0`), Pandas ETL idempotent, SQLAlchemy Core + Psycopg 3 (**11 bảng** có `favorite_places` và `search_history`), fallback SQLite.
5. **Slide 5 – Kế thừa & Mở rộng định tuyến (M04)**: Kế thừa UCS/A* từ Project-CK trên PostgreSQL + Dijkstra mở rộng theo **Địa chỉ TP.HCM / GPS** kiểm tra khung giờ xuất bến thực tế, lối đi bộ OSRM/OSM cục bộ và 4 tiêu chí tối ưu.
6. **Slide 6 – Giao diện Đồng Xanh Minh Bạch & Trải nghiệm đa thế hệ (M05–M08)**: Bảng màu Harvest Daylight (3 chế độ Sáng / Tối / Chữ Lớn & Rõ), navbar 2 dải đỉnh trang, pop-up thông báo, đọc giọng nói `vi-VN`, giữ đăng nhập 30 ngày, cô lập 2 tài khoản, chống bấm lặp & hủy chuyến đang đi.
7. **Slide 7 – Thuật toán gợi ý giờ xuất phát & Biểu đồ giải thích (M09–M10)**: Trung vị (Ngày thường) vs P90 (Đi sớm cho chắc / Hôm nay đi thi), ví dụ 07:30 → 06:56 / 06:45, Plotly tương tác.
8. **Slide 8 – Dashboard & Học máy mở rộng (M11)**: 4 thẻ KPI, 3 thẻ insight, mặc định lọc dữ liệu thật, quy tắc vé `0 đ` vs `NULL`, đánh giá `Ridge Regression` (MAE) vs baseline trung vị.
9. **Slide 9 – Kiểm thử & Phân công (M12–M13)**: **71 ca kiểm thử tự động** (`15` test định tuyến gốc + `56` test tích hợp, tìm đường TP.HCM, theme WCAG & `AppTest` giao diện), bảng phân công Huy & Hoàng.
10. **Slide 10 – Demo trực tiếp & Hỏi đáp (Q&A)**.
