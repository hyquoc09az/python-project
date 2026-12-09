# Sài Gòn – Di Chuyển Xanh

Đồ án cuối kỳ môn Python của Huy và Hoàng. Ứng dụng hướng đến sinh viên đi học bằng Metro và xe buýt tại TP.HCM, với tra cứu lộ trình, nhật ký chuyến đi và gợi ý giờ xuất phát.

## Chạy phần định tuyến hiện có

Dùng Python 3.11 trở lên. Các lệnh dưới đây dùng thư viện chuẩn của Python.

```powershell
python demo.py --route-case pilot
python demo.py --criterion fare
python demo.py --inventory
python -m unittest -v test_routing
```

Ca `pilot` kiểm tra hành trình mẫu Bến tàu thủy Bình An → Ga An Phú → Bến Thành. UCS và A* cho cùng kết quả trên dữ liệu của ca này, gồm 32,5 phút, 11.000 đồng và 1 lần chuyển tuyến. Chế độ mặc định chạy đồ thị đa phương thức và minh họa Naive Bayes bằng dữ liệu độ trễ **mô phỏng**.

## Mã nguồn và dữ liệu

| Đường dẫn | Nội dung |
| --- | --- |
| `src/routing.py` | Tìm hành trình bằng UCS/A* theo thời gian, giá vé hoặc số lần chuyển tuyến. |
| `src/delay.py` | Naive Bayes ước tính độ trễ xe buýt trên tập mô phỏng. |
| `src/route_demo.py` | Đọc dữ liệu, chạy các ca định tuyến và kiểm kê thứ tự trạm buýt. |
| `data/sample/` | Dữ liệu ga, thứ tự trạm theo chiều, bảng vé, đồ thị mẫu và mô tả nguồn. |
| `test_routing.py` | Kiểm thử các thuật toán, cách tính vé, chuyển tuyến và mô hình độ trễ. |

Xem [nguồn và giới hạn dữ liệu](data/sample/README.md) trước khi dùng kết quả để tư vấn chuyến đi.

## Phần nhóm sẽ triển khai

- Streamlit và Folium cho giao diện lập hành trình trên điện thoại.
- Pandas để chuẩn hóa dữ liệu và tính giờ xuất phát từ nhật ký thực tế.
- PostgreSQL, SQLAlchemy Core và Psycopg 3 để lưu mạng lưới và quản lý chuyến.
- Plotly cho biểu đồ giải thích giờ dự phòng và dashboard thống kê.

Mã định tuyến, Naive Bayes, các ca kiểm thử và dữ liệu nền được kế thừa từ Chức năng 1 của đồ án AI Nhóm 24. Phạm Đỗ Nhật Tâm phụ trách Chức năng 1. Ghi nhận tác giả và hỗ trợ bằng AI tiếp tục được giữ trong mã nguồn.
