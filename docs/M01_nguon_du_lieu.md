# M01. Nguồn dữ liệu và phạm vi – Sài Gòn Di Chuyển Xanh

Tài liệu này chốt bộ dữ liệu đầu tiên từ snapshot `Project-CK` để làm căn cứ đối chiếu schema PostgreSQL (M02), viết bộ làm sạch & nhập dữ liệu (M03) và xây dựng đồ thị định tuyến (M04).

## 1. Bảng danh mục nguồn dữ liệu

| File | Loại dữ liệu | URL / Nguồn gốc | Ngày lấy | Trường dùng được | Phạm vi sử dụng | Nhãn dữ liệu |
| --- | --- | --- | --- | --- | --- | --- |
| `data/sample/metro_14_ga.geojson` | 14 ga Metro số 1 | `https://www.citylines.co/api/ho-chi-minh-city/raw_source/stations` | 2026-11-05 | `id`, `name`, `sequence`, `mode`, `coordinates[lon,lat]` | Tra cứu & Tìm đường | Dữ liệu thu thập |
| `data/sample/do_thi_metro.json` | Đồ thị 14 ga, 26 cạnh Metro | Citylines / ước tính 35 km/h + 30s | 2026-11-05 | `nodes`, `edges(from,to,minutes,distance_m_straight)` | Tra cứu & Tìm đường | Ước tính mẫu |
| `data/sample/metro_fares.json` | Bảng vé Metro 14×14 | QĐ 5327/QĐ-UBND (tiền mặt) & thông báo HURC1 20/01/2025 (không tiền mặt) | 2026-11-22 | `cash[origin][dest]`, `cashless[origin][dest]` | Bảng vé định tuyến | Nguồn công bố |
| `data/sample/thu_tu_tram_xe_buyt.csv` | Thứ tự 178 lượt trạm buýt | `https://buyttphcm.com.vn/RouteFinding` & 6 URL Moovit | 2026-11-05 | `route_ref`, `direction`, `sequence`, `stop_occurrence_id`, `stop_name`, `source_url` | **Chỉ tra cứu** (thiếu tọa độ & phút cạnh) | Dữ liệu thu thập |
| `data/sample/nguon_xe_buyt.json` | Siêu dữ liệu 6 tuyến–chiều buýt | `https://buyttphcm.com.vn/RouteFinding` & Moovit | 2026-11-05 | `date`, `directions(route_ref,direction,stops_count,source_url)` | Chỉ tra cứu | Dữ liệu thu thập |
| `data/sample/do_thi_da_phuong_thuc.json` | Đồ thị đa phương thức bản demo | Tổng hợp Project-CK + `metro_fares.json` | 2026-11-22 | `routes`, `waits`, `fares`, `nodes` (36), `edges` (67) | **Tra cứu & Tìm đường** | Ước tính mẫu |
| `data/sample/pilot_bus153_metro1.json` | Ca đối chiếu Pilot | Nhóm Project-CK + `metro_fares.json` | 2026-11-22 | `routes`, `waits`, `fares`, `nodes`, `edges` | Kiểm thử đối chiếu | Ước tính mẫu |
| `data/sample/do_tre_xe_buyt_mo_phong.csv` | Độ trễ buýt cho Naive Bayes | Sinh nội bộ từ `gia_dinh_mo_phong.json` (`seed=24`) | 2026-11-05 | `route_ref`, `period`, `weather`, `delay_minutes`, `delayed`, `split` | Chỉ mô phỏng chờ xe | **Dữ liệu mô phỏng** |

## 2. Phân loại phạm vi: Tra cứu vs Tìm đường

### 2.1. Dữ liệu đủ để tìm đường (`routable = True`)
- **Tuyến Metro số 1 (`M1`)**: 14 ga (`M1-01` Bến Thành → `M1-14` Bến xe Suối Tiên), 26 cạnh có hướng, bảng vé OD 14×14 đầy đủ cho cả `cash` và `cashless`.
- **4 tuyến buýt kết nối trong đồ thị mẫu** (`153_DI`, `153_VE`, `154_DI`, `154_VE`, `155_VONG`, `156V_VONG`): 22 đỉnh buýt có tọa độ trong phạm vi TP.HCM, 23 cạnh chạy buýt, vé đồng giá (153/155/156V: 5.000đ, 154: 6.000đ).
- **18 cạnh đi bộ chuyển tuyến Buýt ↔ Metro**:
  - Ga **Bến Thành (`M1-01`)** ↔ `B155_GA_BEN_THANH` (1,0 phút), `B155_HAM_NGHI` (3,5 phút), `B155_CHO_BEN_THANH` (2,5 phút), `B156V_GA_BEN_THANH` (1,0 phút).
  - Ga **Tân Cảng (`M1-05`)** ↔ `B154_DA_CAU_SG` (9,5 phút).
  - Ga **Thảo Điền (`M1-06`)** ↔ `B154_GA_THAO_DIEN` (1,0 phút).
  - Ga **An Phú (`M1-07`)** ↔ `B153_AN_PHU_DI` (1,5 phút), `B153_AN_PHU_VE` (2,0 phút), `B154_GA_AN_PHU` (1,5 phút).

### 2.2. Dữ liệu chỉ đủ để tra cứu (`routable = False`)
- `thu_tu_tram_xe_buyt.csv`: **178 dòng** thuộc 6 tổ hợp tuyến–chiều:
  - Tuyến `153`: chiều `0` (34 trạm), chiều `1` (32 trạm)
  - Tuyến `154`: chiều `0` (37 trạm), chiều `1` (34 trạm)
  - Tuyến `155`: chiều `0` (18 trạm)
  - Tuyến `156V`: chiều `0` (23 trạm)
- Các dòng này được nạp đầy đủ vào `route_stops` để người dùng tra cứu danh sách trạm theo chiều trên ứng dụng, nhưng **không tự nối vào đồ thị tìm đường** do thiếu tọa độ và thời gian cạnh thực đo.

### 2.3. Dữ liệu mô phỏng
- `do_tre_xe_buyt_mo_phong.csv` (864 train / 288 test) dùng minh họa độ trễ Naive Bayes, luôn hiển thị nhãn **Dữ liệu mô phỏng** và tách biệt hoàn toàn với nhật ký chuyến thực tế trong bảng `trips`.

## 3. Đầu vào đối chiếu với schema PostgreSQL (M02)

- `routes`: `route_code` (PK/UNIQUE), `bus_ref`, `route_name`, `mode` (`metro`|`bus`), `direction`, `wait_min`, `is_routable`, `source_url`, `data_label`.
- `stops`: `stop_code` (PK/UNIQUE), `stop_name`, `mode` (`metro`|`bus`), `lat`, `lon`, `is_routable`, `source_url`.
- `route_stops`: `route_code` (FK), `direction`, `sequence`, `stop_occurrence_id` (UNIQUE), `stop_code` (FK nullable), `stop_name`, `source_url` — khóa duy nhất `(route_code, direction, sequence)`.
- `route_edges`: `from_stop_code` (FK), `to_stop_code` (FK), `mode` (`metro`|`bus`|`walk`), `route_code` (FK nullable cho `walk`), `bus_ref`, `minutes`, `distance_m`, `minutes_source`, `data_label`.
- `fares`: `route_code` (FK), `fare_type` (`flat`|`od`), `payment_method` (`cash`|`cashless`), `origin_stop_code` (FK nullable cho `flat`), `dest_stop_code` (FK nullable cho `flat`), `amount_vnd`, `source_note`.

Chạy kiểm kê tự động: `python -m src.data_catalog` → sinh `data/catalog/data_sources.json`.

> **Ghi chú đồng bộ:** Ngoài 5 bảng mạng lưới trên, schema CSDL hoàn chỉnh (`db/schema.sql`, `src/db/schema.py`) có tổng cộng **11 bảng** (gồm thêm `users`, `saved_routes`, `trips`, `trip_legs`, `favorite_places`, `search_history`). Các tập dữ liệu mở rộng phục vụ tra cứu và tìm đường theo địa chỉ tại TP.HCM (`data/hcm_transit/`, `data/osm/`) được mô tả chi tiết tại [docs/BAN_DO.md](BAN_DO.md) và [data/osm/README.md](../data/osm/README.md).
