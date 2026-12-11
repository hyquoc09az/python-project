# KỊCH BẢN DEMO & DÀN Ý SLIDE THUYẾT TRÌNH (M13)

## Phần A: Kịch bản demo trực tiếp (7–8 phút)

### Chuẩn bị trước buổi demo
```powershell
python scripts/setup_demo.py
python -m streamlit run app.py
```
Mở trên laptop (chế độ Responsive Mobile 390×844) hoặc điện thoại cùng mạng LAN.

### Các cảnh demo lần lượt
1. **Cảnh 1 – Đăng nhập & cô lập người dùng (Hoàng, 1 phút)**
   - Đăng nhập tài khoản `huy` / `huy123`.
   - Giới thiệu thanh điều hướng 1 chạm trên điện thoại: *Lập hành trình · Chuyến của tôi · Thống kê · Tra cứu tuyến*.
2. **Cảnh 2 – Lập hành trình "Đi học đúng giờ" (Huy, 2 phút)**
   - Chọn hành trình quen thuộc `⭐ Nhà → Trường (Bình An → Bến Thành)`, giờ cần có mặt `07:30`.
   - Chế độ **Ngày thường**: hiển thị ngay giờ xuất phát **06:56** (trung vị 34 phút, `n=11`), chi phí `11.000 đ`, 1 lần chuyển tuyến.
   - Chuyển sang **Hôm nay đi thi**: giờ xuất phát đổi ngay thành **06:45** (P90 = 45 phút, dự phòng `+11` phút).
   - Mở **Vì sao chọn giờ này?** để xem biểu đồ Plotly từng chuyến và vùng dự phòng.
   - Cuộn xem danh sách chặng và bản đồ Folium (màu xanh dương Metro, xanh lá Buýt, cam nét đứt Đi bộ).
   - Bấm **💾 Lưu chuyến dự kiến**.
3. **Cảnh 3 – Ghi nhận chuyến thực tế trên điện thoại (Hoàng, 2 phút)**
   - Chuyển sang tab **Chuyến của tôi** → thấy ngay thẻ chuyến dự kiến ở đầu màn hình.
   - Bấm **▶️ Bắt đầu chuyến ngay** → lưu mốc thời gian vào PostgreSQL.
   - Tải lại trang (F5) → chứng minh ứng dụng vẫn nhận diện đúng chuyến đang đi.
   - Bấm **✅ Đã đến nơi**, nhập tiền thực trả (hoặc thử 1 chuyến vé `0 đ` và 1 chuyến để trống chưa ghi tiền).
   - Trình bày sự khác biệt giữa `0 đ (Miễn phí / 0 đồng)` và `Chưa ghi tiền`.
4. **Cảnh 4 – Dashboard thống kê & Học máy mở rộng (Hoàng & Huy, 1.5 phút)**
   - Mở tab **Thống kê**: xem KPI, biểu đồ chi phí theo tuần, số chuyến theo tuyến, so sánh Dự kiến vs Thực tế.
   - Lọc theo nguồn `Chỉ nhật ký thực tế` vs `Tất cả` để thấy tách biệt dữ liệu minh họa và dữ liệu thật.
   - Mở phần **Đánh giá học máy mở rộng (scikit-learn MAE vs Baseline trung vị)**.
5. **Cảnh 5 – Tra cứu 178 trạm buýt & Cô lập tài khoản thứ 2 (Huy, 1 phút)**
   - Mở **Tra cứu tuyến**, chọn tuyến `153`, tìm từ khóa `An Phú`.
   - Đăng xuất, đăng nhập `hoang` / `hoang123` → chỉ thấy hành trình `Bình Khánh → Ga Hòa Hưng` của Hoàng, không thấy nhật ký của Huy.

---

## Phần B: Dàn ý Slide thuyết trình (10 slide)

1. **Slide 1 – Trang bìa**: *Sài Gòn – Di Chuyển Xanh* · Ứng dụng tra cứu GTCC & gợi ý giờ xuất phát cho sinh viên TP.HCM · Nhóm Hồ Quốc Huy & Võ Nguyễn Minh Hoàng.
2. **Slide 2 – Bài toán thực tế**: Vì sao sinh viên hay đi trễ dù biết thời gian ước tính? (biến động chờ xe, chuyển tuyến, ngày thi cần dự phòng).
3. **Slide 3 – Phạm vi dữ liệu & M01**: 14 ga Metro, bảng vé QĐ 5327/QĐ-UBND, 178 dòng thứ tự trạm 4 tuyến buýt (phân biệt tra cứu vs tìm đường vs mô phỏng).
4. **Slide 4 – Kiến trúc công nghệ & PostgreSQL (M02–M03)**: Python, Streamlit, Pandas ETL idempotent, SQLAlchemy Core + Psycopg 3 (9 bảng).
5. **Slide 5 – Kế thừa & Mở rộng định tuyến (M04)**: Kế thừa UCS/A* từ Project-CK → nạp từ PostgreSQL, 3 tiêu chí, gộp nhãn phương án.
6. **Slide 6 – Trải nghiệm trên điện thoại (M05–M08)**: Bố cục 1 cột, giờ xuất phát & nút hành động trước bản đồ Folium, xác thực cô lập 2 tài khoản, chống bấm lặp.
7. **Slide 7 – Thuật toán gợi ý giờ xuất phát & Biểu đồ giải thích (M09–M10)**: Trung vị (Ngày thường) vs P90 (Hôm nay đi thi), ví dụ 07:30 → 06:56 / 06:45, Plotly tương tác.
8. **Slide 8 – Dashboard & Học máy mở rộng (M11)**: Tổng hợp Pandas + Plotly, quy tắc vé 0 đ vs NULL, đánh giá Ridge MAE vs baseline trung vị.
9. **Slide 9 – Kiểm thử & Phân công (M12–M13)**: 15 test định tuyến + 8 bộ test tích hợp M01–M12, bảng phân công Huy & Hoàng.
10. **Slide 10 – Demo trực tiếp & Hỏi đáp (Q&A)**.
