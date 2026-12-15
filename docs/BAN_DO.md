# Bản đồ và khung hoạt động

## Nguồn và phạm vi

| Thành phần | Cách dùng |
| --- | --- |
| Bản đồ | Folium, Leaflet và nền © OpenStreetMap contributors. Bản đồ tổng quan (`city_map`) chọn lọc tối đa **80** trạm trung chuyển lớn từ **4.347** trạm đang khai thác (trong 4.397 dòng của `stops.csv`), đồng thời hiển thị tuyến và 14 ga Metro 1 cùng nút định vị `LiveGPSControl` (`44px`). |
| Tìm kiếm địa điểm | Kết hợp **Photon** (`lang=default` + `bbox` TP.HCM) khi trực tuyến với danh mục cục bộ gồm **14 ga Metro số 1** (`metro_14_ga.geojson`), **14 địa danh TP.HCM phổ biến** (`_POPULAR_LANDMARKS`) và **4.347 trạm buýt đang khai thác**; hỗ trợ nút `📍 Vị trí hiện tại` (GPS + reverse geocode) ngay trong ô tìm kiếm (`place_search.py`). |
| Buýt | Dùng cặp `RouteId` và `RouteVarId` để ghép `variants.csv`, `stop_sequence.csv` và `route_shapes.ndjson`. 297 biến thể trong danh mục (150 mã tuyến) có thứ tự trạm và đường chạy. Dùng cùng mã tuyến để tra khung chạy hằng ngày từ [dữ liệu OSM](../data/osm/README.md). Chưa xác minh mọi lượt của hai nguồn là tương đương. |
| Metro 1 | [Thông báo HURC1](https://hurc.metrohcm.ttgt.vn/xem-tin?id=887&lang=vi-vn&tenant=hurc) từ 02/12/2026. `metro_service.csv` phân biệt thứ Hai đến thứ Năm, thứ Sáu, cuối tuần và ngoại lệ 24, 31/12/2026. Cập nhật tệp khi thay đổi lịch. |
| Tuyến kết nối | Đồ thị mẫu trong `data/sample/do_thi_da_phuong_thuc.json`. Khung giờ theo [nguồn Moovit từng chiều](../data/sample/nguon_xe_buyt.json), đối chiếu ngày 13/12/2026. Một số điểm dừng và đầu bến trong đồ thị mẫu có thể khác thực tế. |
| Đi bộ | [OSRM FOSSGIS](https://routing.openstreetmap.de/about.html) với máy chủ `routed-foot`. Khi thiếu mạng, thử tìm đường trên các trích đoạn trong `walk_sample.geojson`. Ngoài phạm vi đó chỉ nối nét đứt và cung cấp liên kết mở Google Maps. |

## Giờ cho các chặng trong đồ thị mẫu

| Tuyến và chiều | Khung hoạt động |
| --- | --- |
| 153 từ Bình An | 05:30–22:30 |
| 153 về Bình An | 05:00–21:45 |
| 154 từ Dạ Cầu Sài Gòn | 05:05–22:10 |
| 154 về Dạ Cầu Sài Gòn | 05:05–22:05 |
| 155, 156V | 05:00–22:00 |
| Metro 1 thứ Hai đến thứ Năm | 05:00–22:00 |
| Metro 1 thứ Sáu đến Chủ nhật và hai ngày ngoại lệ | 05:00–23:00 |

Ứng dụng kiểm tra giờ dự kiến lên từng xe so với khung hoạt động của tuyến theo giờ Việt Nam (`departures.csv`, `metro_service.csv`). Xe đã lên trước giờ đóng tuyến có thể tới đích sau giờ đóng. Lịch qua nửa đêm được xét thêm từ ngày trước đó. Thời gian xuất bến ở đầu tuyến chưa đủ để biết giờ xe tới từng trạm, nhất là chuyến đầu hoặc cuối. Chưa có GPS trực tiếp cho vị trí xe buýt. Nên đối chiếu [cổng xe buýt TP.HCM](https://buyttphcm.com.vn/) trước khi đi.

## Thuật toán và giới hạn

- Hành trình theo địa chỉ dùng Dijkstra đa tiêu chí trên các đoạn có hướng với 4 phương án so sánh (**Nhanh nhất**, **Tiết kiệm nhất**, **Ít chuyển tuyến**, **Ít đi bộ nhất**). Khi hẹn giờ đến (*Đến trước*), duyệt ngược từ đích và trừ thời gian đi bộ, chờ và đi xe. Mỗi lần đổi xe có thể đi bộ giữa hai trạm cách nhau tối đa 220 m theo đường thẳng (có kiểm tra rào cản nếu đường đi bộ thực tế vượt quá 750 m).
- Tìm tối đa 12 trạm trong bán kính 1,5 km ở mỗi đầu (chỉ tính các trạm có trạng thái `Đang khai thác`). Khi có phản hồi ma trận đi bộ, xếp theo quãng đường và loại đường dài hơn 2 km. Ứng dụng có thể chọn trạm xa hơn để giảm thời gian cả hành trình, đồng thời cảnh báo nếu phương án ít đi bộ bị chậm hoặc đổi xe bất thường. Người dùng cũng có thể chỉ định trạm đầu.
- Thời gian mỗi lượt buýt được chia cho các đoạn theo trọng số khoảng cách cộng 90 m mỗi lần dừng. Chờ trung bình bằng nửa giãn cách chuyến tham khảo, mặc định 8 phút khi thiếu. Với lối đi chưa xác minh, lấy khoảng cách thẳng nhân 1,3 rồi chia cho tốc độ giả định 75 m/phút. Khi nhận đường đi bộ chi tiết, kiểm tra lại giờ lên xe. Đây là phương án ước tính, chưa bảo đảm ngắn nhất sau khi hiệu chỉnh.
- Mạng mở rộng lấy được giờ theo mã cho 115 mã buýt trong danh mục 150 mã, thêm 4 tuyến mẫu và Metro 1. Dữ liệu không khớp hoặc thiếu lịch không được tự coi là chạy cả ngày. Dùng mạng mẫu trong cơ sở dữ liệu để so sánh giá vé và xem gợi ý theo nhật ký.
- Khi lưu hành trình theo địa chỉ, bảng `trips` lưu tên hai đầu và các chặng (tọa độ tự do mã hóa dạng `GEO:lat,lon` trong `trip_legs.from_stop_code` / `to_stop_code`), còn `saved_routes` lưu thêm metadata địa chỉ tiền tố `ADDR:` trong cột `notes`; hai khóa ngoại trạm ở `trips` để trống (`NULL`) để không thêm địa chỉ người dùng vào danh mục trạm dùng chung.

## Dịch vụ trực tuyến

Tra cứu trực tuyến gửi từ khóa tới [Photon](https://github.com/komoot/photon) (`lang=default` trong `bbox=106.35,10.35,107.05,11.16`) và tọa độ tới OSRM. Không nhập thông tin riêng tư. Máy chủ công cộng chỉ phù hợp cho thử nghiệm thưa, có bộ nhớ đệm và giới hạn một yêu cầu mỗi 1,05 giây trên mỗi tiến trình. Không dùng cho truy vấn hàng loạt. Trước khi mở cho nhiều người dùng, hãy đặt biến môi trường `GEOCODER_URL` tới API tìm kiếm Photon riêng và `FOOT_URL` tới máy chủ OSRM cấu hình hồ sơ đi bộ. Hồ sơ được xác định bởi máy chủ chạy dữ liệu đi bộ, dù đường dẫn tương thích OSRM chứa `v1/driving`.
