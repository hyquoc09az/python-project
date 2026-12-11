# Mạng lưới OpenStreetMap tại TP.HCM

**Nguồn hình học và trạm: © OpenStreetMap contributors.** Hai tập dữ liệu phái sinh trong thư mục này được cung cấp theo [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [Ghi nguồn OpenStreetMap](https://www.openstreetmap.org/copyright).

## Snapshot trong repo

| Tệp | Nội dung | Cách ứng dụng sử dụng |
| --- | --- | --- |
| `bus_routes.json` | 341 quan hệ tuyến buýt, 176 mã tuyến khác nhau có giá trị và 14.220 lượt trạm ghi trong các quan hệ. | Tra cứu tuyến, chiều hoặc biến thể, đường chạy và thứ tự trạm có tọa độ. Một trạm vật lý có thể xuất hiện nhiều lần. |
| `metro_line_1.json` | Hai quan hệ chiều đi và về của Metro số 1 Bến Thành – Bến xe Suối Tiên. | Tra cứu hình học toàn tuyến. Trang Lập hành trình cắt đường chạy giữa các ga bằng tọa độ ga đang dùng trong ứng dụng. |

Tập buýt giữ quan hệ có ít nhất một tọa độ trạm hoặc một đỉnh đường chạy nằm trong đường bao OSM TP.HCM sau sáp nhập (`VN-SG`, lớp `prov34.json`). Giữ toàn bộ đường chạy của quan hệ được chọn, kể cả phần đi sang địa phương khác. Tập Metro lấy các quan hệ có loại `subway` và mã `L1`. Đây là ảnh chụp dữ liệu OSM ngày **10/10/2026** đã được đơn giản hóa trước khi đưa vào dự án. Số tuyến đang khai thác và mức độ bao phủ từng khu vực cần đối chiếu với danh mục của đơn vị vận hành.

Nguồn trung gian của Trương Nhật Duy được cố định tại commit `69f7b2b0ecdd49bc124b9e2d9e9a72f6c3b7ce44`. [Tuyến buýt](https://github.com/truong-nhat-duy/metro1-hcmc-site/blob/69f7b2b0ecdd49bc124b9e2d9e9a72f6c3b7ce44/data/bus_routes.json) · [Đường sắt](https://github.com/truong-nhat-duy/metro1-hcmc-site/blob/69f7b2b0ecdd49bc124b9e2d9e9a72f6c3b7ce44/data/rail.json) · [Ranh giới tỉnh/thành OSM](https://github.com/truong-nhat-duy/metro1-hcmc-site/blob/69f7b2b0ecdd49bc124b9e2d9e9a72f6c3b7ce44/data/prov34.json) · [Thông báo giấy phép dữ liệu bên thứ ba](https://github.com/truong-nhat-duy/metro1-hcmc-site/blob/69f7b2b0ecdd49bc124b9e2d9e9a72f6c3b7ce44/THIRD_PARTY_NOTICES.md).

### Cấu trúc

- `id` là mã quan hệ tuyến OSM nếu nguồn cung cấp. `ref` là mã tuyến, `n` là tên biến thể, `fr` và `to` là đầu tuyến theo nguồn.
- `s` là các điểm dừng theo thứ tự nguồn dạng `[kinh độ, vĩ độ, tên]`. Một số quan hệ có ít trạm hoặc thiếu trạm. `g` là hình học GeoJSON `LineString` hoặc `MultiLineString`, cùng hệ tọa độ WGS84.
- `iv` và `oh`, nếu có, là khoảng cách chuyến và khung hoạt động ghi trên OSM. Cần lịch công bố hoặc dữ liệu thực tế để dùng cho tính giờ đến.

## Nguồn bổ sung cho đồ thị tìm đường

| Nguồn | Dữ liệu có thể dùng | Trạng thái |
| --- | --- | --- |
| [Cổng xe buýt TP.HCM](https://buyttphcm.com.vn/RouteFinding) và [tham chiếu đầu đọc EBMS từ đề tài Fulbright](https://github.com/anninhn/hcmc-transit-accessibility) | Danh mục tuyến và biến thể, thứ tự trạm, hình học, biểu đồ chạy xe. Các điểm đọc được ghi nhận gồm `getallroute`, `getvarsbyroute`, `getstopsbyvar`, `getpathsbyvar`, `gettimetablebyroute` và `gettripsbytimetable`. | Đã xác định đầu mối từ mã nguồn nghiên cứu và [bài mô tả của Fulbright](https://fsppm.fulbright.edu.vn/vn/tin-tuc-su-kien/tin-tuc-fsppm/hon-5-trieu-hanh-trinh-tu-mot-luan-van-thanh-mot-tam-ban-do-biet-tho/). Lần này chưa tải được phản hồi API để dùng trong dự án. |
| [Geofabrik Vietnam](https://download.geofabrik.de/asia/vietnam.html) | Bản trích OSM dạng PBF, phù hợp để cắt mạng đường bộ, lối đi và đường sắt theo ranh giới TP.HCM. | Nguồn cập nhật cho bước dựng đồ thị đi bộ thật, có thể xử lý cục bộ để tạo các cạnh chuyển tuyến. |
| [HCMGIS – Tuyến xe buýt](https://portal.hcmgis.vn/layers/geonode%3Apolyline_tuyenxebus) | Lớp tuyến dạng đường, cập nhật tháng 12/2021. | Hữu ích làm mốc đối chiếu lịch sử. |
| [BDC Data Hackathon 2025](https://github.com/huynguyentuank22/BDC-Data-Hackathon-2025) | Mô tả dữ liệu GPS xe buýt ẩn danh tháng 04/2025 và bảng trạm phục vụ phân tích thời gian chạy. | Repo công khai đã kiểm tra có notebook và kết quả phân tích. Bộ GPS và bảng trạm gốc được mô tả trong README chưa có trong cây tệp đã kiểm tra. |

**Phạm vi trong app.** Trang **Tra cứu** hiển thị snapshot OSM. Trang **Lập hành trình** dùng đồ thị đã nạp trong cơ sở dữ liệu để tính đường đi, thời gian và vé. Nếu nhận diện được tuyến, chiều và các điểm dừng gần cùng một đoạn đường OSM nối liền, bản đồ tô nét liền. Chặng đi bộ hoặc chặng thiếu hình học khớp được hiển thị bằng nét đứt nối trạm. Chẳng hạn, tọa độ Bến tàu thủy Bình An trong đồ thị mẫu lệch hơn 500 m so với điểm dừng đầu tuyến 153 trên snapshot, nên chặng này vẫn dùng nét đứt.
