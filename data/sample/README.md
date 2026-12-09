# Dữ liệu mẫu cho định tuyến Metro và xe buýt

## Cập nhật bảng vé Metro ngày 22/11/2026

`metro_fares.json` chứa bảng 14 × 14 ga cho vé lượt tiền mặt và không tiền mặt, đơn vị VND. Bảng tiền mặt được chép từ ảnh phụ lục Quyết định 5327/QĐ-UBND ngày 21/11/2024. Bảng không tiền mặt được tính giảm 1.000 đồng trên mỗi cặp ga khác nhau theo thông báo HURC1 ngày 20/01/2025. URL gốc và phương pháp nằm trong JSON. Đây là bảng theo các nguồn công bố đã tìm được, chưa xác nhận mọi thay đổi sau ngày ban hành hoặc ưu đãi theo thời điểm.

Đồ thị đa phương thức dùng bảng vé ga lên–xuống không tiền mặt thay cho vé đồng giá 6.000 đồng. Ca `pilot` dùng hàng vé xuất phát An Phú từ bảng này, ánh xạ sang mã ga riêng của ca. Phần tử đường chéo bằng 0 là quy ước không di chuyển trong đồ thị, không mô tả phí ra lại cùng ga sau khi qua cổng. Ví dụ Bến Thành–Bến xe Suối Tiên là 20.000 đồng tiền mặt, 19.000 đồng không tiền mặt. An Phú–Bến Thành là 7.000/6.000 đồng tương ứng.

Demo mặc định (`python demo.py`) chạy đồ thị mẫu đa phương thức, bật Bayes với `morning_peak/rain`: 63,4305 phút, 17.000 đồng, 2 lần chuyển tuyến. Ca `metro` độc lập chưa nạp bảng vé. Ca `multimodal` và `pilot` dùng bảng vé nhúng trong JSON tương ứng. Giá và nguồn xe buýt cần được kiểm tra riêng.

Người phụ trách sử dụng và kiểm tra dữ liệu Chức năng 1: **Phạm Đỗ Nhật Tâm (50.01.103.066)**. Tên này là phân công trong dự án, không thay tác giả của các tập dữ liệu gốc.

`pilot_bus153_metro1.json` là bản đã chuyển sang schema dùng cho demo và ghi Phạm Đỗ Nhật Tâm là người phụ trách. Bản pilot gốc do nhóm cung cấp ghi Hồ Quốc Huy trong metadata. Số liệu chờ, thời gian chạy, tọa độ, vé buýt và lối đi trong pilot do nhóm cung cấp. Lệnh `python demo.py --route-case pilot` kiểm tra phép tính trên các số liệu mẫu đó.

### Đối chiếu yêu cầu Chức năng 1 ngày 22/11/2026

| Yêu cầu | Kết quả kiểm tra | Tình trạng |
| --- | --- | --- |
| 14 ga Metro | 14 ga, 26 cạnh hai chiều trong `do_thi_metro.json` | Đã nạp; phút cạnh là ước tính. |
| Ít nhất 20 điểm dừng buýt thuộc 4 tuyến | Đồ thị mẫu có 22 đỉnh buýt gán cho 153, 154, 155, 156V | Chưa xác minh 22 điểm dừng vật lý riêng biệt, chiều và tọa độ từng trạm. |
| Cạnh đi bộ ga–trạm | Đồ thị mẫu có 18 cạnh; pilot có lối An Phú 1,5 phút | Chưa có bằng chứng tuyến đi bộ, cửa ga và chỗ qua đường. |
| Trạng thái, chờ, phạt chuyển | UCS/A* giữ tuyến đang đi và tuyến trước; chỉ cộng chờ khi lên xe | Đã kiểm thử trên ca mẫu; phạt chuyển mặc định 0 trong pilot, là giả định cần ghi rõ. |
| Ba tiêu chí và vé | Code hỗ trợ thời gian, chuyển, tiền; pilot cho 11.000 đồng ở ca Bình An→Bến Thành | Bảng vé Metro có nguồn riêng; giá buýt và ca pilot cần đối chiếu. Pilot chỉ có hàng vé xuất phát An Phú, chưa đủ để tối ưu tiền trên mọi cặp; bảng đầy đủ 14 × 14 được dùng trong ca đa phương thức. |
| Bayes theo giờ/thời tiết | Học 864 dòng train, kiểm 288 dòng test, tăng chờ khi lên buýt trong ca đa phương thức | Dữ liệu trễ mô phỏng, không phản ánh độ chính xác ngoài thực tế; pilot 32,5 phút chưa bật Bayes. |

CSV gốc ghi “Ga Metro An Phú” ở **153 chiều 1, thứ tự 11** theo hướng Ga Tàu Thuỷ Bình An → Liên Phường. Nhãn `153_DI` trong pilot cần được đối chiếu với quy ước chiều 0/1 của CSV trước khi dùng như thông tin hành khách. Ca pilot cũng có cạnh Metro An Phú→Thủ Đức đi tắt qua các ga trung gian, nên chỉ dùng các cạnh đã đi trong hành trình Bình An→Bến Thành để giải thích phép cộng 32,5 phút.

## Đồ thị mẫu đa phương thức (`do_thi_da_phuong_thuc.json`)

Đồ thị mẫu tích hợp Metro, buýt và đi bộ để kiểm tra thuật toán. **Chưa đủ bằng chứng để xác nhận đạt toàn bộ yêu cầu dữ liệu thực của Chức năng 1**:
- **14 ga Metro số 1 (Bến Thành – Suối Tiên)**: mã chuẩn `M1-01` đến `M1-14` (tọa độ từ Citylines / MAUR).
- **22 đỉnh buýt gán cho 4 tuyến có thật** (chưa xác minh 22 điểm dừng vật lý riêng biệt):
  - **Tuyến 153 (VinBus)**: 6 trạm (3 chiều đi, 3 chiều về nối Bến tàu thủy Bình An ↔ The Global City; kết nối Ga An Phú `M1-07`).
  - **Tuyến 154 (Dạ Cầu Sài Gòn ↔ Chung cư Bình Khánh)**: 5 trạm (kết nối Ga Tân Cảng `M1-05`, Thảo Điền `M1-06`, An Phú `M1-07`).
  - **Tuyến 155 (Tuyến nhánh Bến Thành)**: 5 trạm (kết nối Ga Bến Thành `M1-01`).
  - **Tuyến 156V (Công viên 23/9 ↔ Ga Hòa Hưng / Sài Gòn ↔ Phan Đăng Lưu)**: 6 trạm (kết nối Ga Bến Thành `M1-01`).
- **Các cạnh đi bộ nối ga – trạm lân cận**: 18 cạnh có thời gian mẫu; cần bản đồ hoặc khảo sát lối qua đường và vị trí cửa ga để xác nhận.
- **Tổng quy mô**: **36 đỉnh (nodes)**, **67 cạnh (edges)** (26 Metro + 23 Bus + 18 Walk).

### Bảng giá vé và thời gian chờ trong dữ liệu mẫu

Các mức chờ dưới đây là giả định mô phỏng; giá buýt và ghi chú nguồn chung chưa được xác minh cho từng tuyến/chiều. Phạt chuyển mặc định là 0 trong ca đa phương thức và pilot.
- **Metro số 1**: Bảng OD không tiền mặt theo nguồn lưu trong `metro_fares.json`; chờ giả định 3,0 phút, không xác nhận tần suất thực tế.
- **Tuyến 153**: 5.000 VNĐ/lượt (xe buýt điện VinBus); chờ trung bình 8,0 phút.
- **Tuyến 154**: 6.000 VNĐ/lượt (TTQL Giao thông công cộng TP.HCM / Moovit); chờ trung bình 8,0 phút.
- **Tuyến 155**: 5.000 VNĐ/lượt (TTQL Giao thông công cộng TP.HCM / Moovit); chờ trung bình 7,5 phút.
- **Tuyến 156V**: 5.000 VNĐ/lượt (TTQL Giao thông công cộng TP.HCM / Moovit); chờ trung bình 7,5 phút.
- **Đi bộ**: 0 VNĐ, không thời gian chờ.

### Heuristic admissible cho A*
- Hàm heuristic: $h(u) = \text{khoảng cách Haversine}(u, \text{goal}) / v_{\max}$ với $v_{\max} = 120\text{ km/h}$.
- Đã kiểm tra tự động trên toàn bộ 67 cạnh: $0/67$ cạnh vi phạm điều kiện khoảng cách hai đầu cạnh / vận tốc tối đa ≤ phút cạnh mẫu. Đây là kiểm tra trên đồ thị mẫu, không phải thời gian đo thực tế.

---

## Danh mục file dữ liệu thu thập và mẫu

| File | Nguồn và ý nghĩa | Hạn chế |
| --- | --- | --- |
| `do_thi_da_phuong_thuc.json` | Đồ thị mẫu 36 đỉnh, 67 cạnh (Metro 1, Buýt 153, 154, 155, 156V, đi bộ). | Vé Metro theo bảng OD; phút cạnh buýt/đi bộ là số mẫu, chưa có bằng chứng đo đạc. |
| `pilot_bus153_metro1.json` | Ca thí điểm Buýt 153 kết nối Ga Metro An Phú `M1-07`. | Chỉ gồm 1 tuyến buýt 153. |
| `do_thi_metro.json` | 14 ga, 26 cạnh có hướng; URL Citylines nằm trong file | Phút ước tính theo khoảng cách thẳng / 35 km/h + 0,5 phút; không phải lịch chạy đo được. `fare_vnd=null`. |
| `metro_14_ga.geojson` | Tọa độ ga từ bộ thu thập, giữ nguyên | Không phải tọa độ cửa ga, không chứng minh đường đi bộ. |
| `thu_tu_tram_xe_buyt.csv` | Thứ tự trạm, URL Moovit từng hàng | Không có mã trạm vật lý, tọa độ, thời gian chạy/chờ hoặc vé. |
| `nguon_xe_buyt.json` | Ngày thu thập 05/11/2026, sáu URL tuyến/chiều, cổng tra cứu chính thức | Snapshot cần đối chiếu thực địa; không tự đồng nhất 156V với 156. |
| `do_tre_xe_buyt_mo_phong.csv` | 1.152 quan sát mô phỏng, 864 train + 288 test | Không phải log xe buýt thực tế. |
| `gia_dinh_mo_phong.json` | Seed 24; công thức sinh trễ, giờ địa phương, thời tiết và phân tầng | Chỉ dùng kiểm thử quy trình Bayes. |
| `metro_fares.json` | Bảng vé Metro tiền mặt/không tiền mặt, nguồn và cách chuyển đổi | Chưa xác nhận thay đổi sau ngày công bố. |

Không dùng snapshot dự báo mưa 05/11/2026 làm thời tiết hôm nay. Demo chọn `--period` và `--weather` thủ công, giữ cố định trong toàn hành trình; chưa cập nhật khung giờ khi xe đến trạm sau.

## Kiểm kê buýt trước khi dựng cạnh

Chạy `python demo.py --inventory`.

| Tuyến | Chiều theo nguồn | Số hàng | Số tên khác nhau (không phân biệt hoa/thường) | Mã lần xuất hiện cần bổ sung |
| --- | --- | --- | --- | --- |
| 153 | 0 | 34 | 34 | 153-0-1 đến 153-0-34 |
| 153 | 1 | 32 | 32 | 153-1-1 đến 153-1-32 |
| 154 | 0 | 37 | 36 | 154-0-1 đến 154-0-37 |
| 154 | 1 | 34 | 34 | 154-1-1 đến 154-1-34 |
| 155 | 0 | 18 | 17 | 155-0-1 đến 155-0-18 |
| 156V | 0 | 23 | 19 | 156V-0-1 đến 156V-0-23 |

Tổng 178 hàng, 112 tên khác nhau trên 4 mã tuyến. Tên khác nhau chưa chứng minh số điểm dừng vật lý riêng biệt; tên trùng cũng có thể chỉ hai phía đường hoặc nhiều vị trí khác nhau. `stop_occurrence_id` chỉ là tuyến–chiều–thứ tự. Chưa tuyên bố đạt yêu cầu đồ thị có 20 điểm dừng thực tế đã xác minh. Chưa có chiều 1 của 155/156V trong dữ liệu; không tự đảo chiều hoặc tự suy ra vòng tuyến.

Mỗi hàng trong sáu khoảng mã trên cần bổ sung: `physical_stop_id`, `lat`, `lon`, phía đường/hướng đón, nguồn và ngày kiểm tra. Mỗi cặp trạm liên tiếp cần thời gian chạy (đo hoặc ước tính có phương pháp); mỗi tuyến/chiều cần headway hoặc chờ trung bình, khung giờ áp dụng, vé lượt, loại hành khách và cách thanh toán, nguồn/ngày hiệu lực. Danh sách tên chính xác nằm tại CSV, không đổi tên hoặc ghép trạm theo chuỗi.

Nơi tra: [cổng tuyến Trung tâm Quản lý giao thông công cộng](https://buyttphcm.com.vn/RouteFinding), URL Moovit theo đúng `route_ref` và `direction` trong `nguon_xe_buyt.json`, bảng trạm/biển tuyến tại chỗ. Có thể đối chiếu OSM nhưng phải kiểm tra hướng và giấy phép; không lấy tâm ga làm điểm dừng buýt.

## Ca An Phú còn thiếu gì?

Ứng viên đúng là **153 chiều 1**, hướng danh sách **Ga Tàu Thuỷ Bình An → Liên Phường**:

| Mã trong CSV | Trạm | Cần bổ sung để chạy ca tối thiểu |
| --- | --- | --- |
| 153-1-10 | Đường Xuân Thuỷ | Mã trạm thực, tọa độ đúng phía đường, giờ/headway để tính chờ, thời gian chạy đến 153-1-11, vé 153 có nguồn. |
| 153-1-11 | Ga Metro An Phú | Mã trạm thực, tọa độ đúng phía đường; xác minh nơi xuống xe, cửa Metro tiếp cận được. |
| 153-1-12 | Cát Lái | Đối chiếu để xác nhận đúng chiều và thứ tự; nếu kéo dài hành trình, cần đủ tọa độ và thời gian cạnh 11→12. |
| M1-07 | An Phú | Vị trí cửa ga cụ thể; đường đi từ 153-1-11 qua vỉa hè/cầu vượt/vạch sang đường, chiều đi được, khoảng cách thực, phút đi bộ và nguồn/ảnh khảo sát. |
| M1-07 → M1-08 | An Phú → Rạch Chiếc | Đã có cạnh Metro ước tính 3,21 phút; còn thiếu chờ theo giờ đã xác minh; vé OD đã có trong đồ thị đa phương thức. |

Tra trạm 153 theo URL chiều **1** trong nguồn buýt; khảo sát hoặc bản đồ lối đi bộ đã kiểm chứng để nối trạm với cửa ga; tra cửa ga, chờ và bảng vé ở HCMC Metro/HURC1 hoặc bảng niêm yết ga. Không nối 153-1-11 với M1-07 chỉ vì tên gần giống. Các cạnh mẫu đã có trong JSON, nhưng chưa xác minh được lối đi và điểm dừng ngoài thực tế.

## Vé và nguồn cần hoàn thiện

[Thông tin công bố vé Metro từ 21/01/2025](https://hcmcpv.org.vn/tin-tuc/tim-kiem/t%C3%B9-ngay-21-1-2025-metro-s%C3%B3-1-ch%C3%ADnh-th%C3%BAc-thu-ph%C3%AD-voi-nhieu-loai-ve-va-phuong-thuc-thanh-toan-l-1491933370) nêu vé lượt phụ thuộc quãng đường và hình thức thanh toán. Khoảng giá chung không đủ để điền giá cặp ga. Bảng ga lên–xuống đã lưu trong `metro_fares.json` cùng nguồn công bố; cần tiếp tục xác minh hiệu lực hiện tại. Code thanh toán một vé khi xuống xe, không cộng vé từng ga.

[Thông báo điều chỉnh 155/156 ngày 20/03/2025](https://ttbc-hcm.gov.vn/tp-hcm-thong-bao-dieu-chinh-lo-trinh-tuyen-xe-buyt-so-155-va-156-1018233.html) là đầu mối đối chiếu tuyến và giá. Không áp giá 156 cho mã 156V khi chưa xác minh, không coi thông báo cũ là xác nhận hiện trạng 2026. Đồ thị đã có bảng vé Metro theo nguồn lưu và các mức vé buýt do nhóm cung cấp; cần xác minh riêng giá buýt.

Demo đã so sánh được tiền vé theo dữ liệu mẫu; **chưa xác nhận giá hành trình thực tế hiện hành**. Khi thiếu một bảng vé, tiêu chí `fare` từ chối so sánh toàn bộ đồ thị; không bỏ riêng tuyến thiếu vé và không coi giá thiếu là 0. Ca giả lập trong `src/route_demo.py` dùng vé 4.000/6.000/7.000 để thử thuật toán; đây không phải giá tuyến thật. Đi bộ không mua vé nên có giá 0 đã biết.

## Kiểm thử

Chạy `python -m unittest -v test_routing`. Bộ kiểm thử đối chiếu kết quả UCS/A*, cách tính vé, số lần chuyển tuyến và việc tách tập huấn luyện/kiểm tra của Naive Bayes. Việc xác minh tọa độ, giá vé hiện hành và thời gian thực tế cần đối chiếu nguồn hoặc khảo sát.
