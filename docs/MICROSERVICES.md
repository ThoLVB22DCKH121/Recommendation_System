# Kiến trúc microservices

[Sơ đồ triển khai và luồng tạo khuyến nghị](../README.md#kiến-trúc-hệ-thống) mô tả bản chạy với Nginx.
React dựng trang chủ từ các yêu cầu độc lập. Chỉ hai dịch vụ FastAPI trao đổi qua HTTP nội bộ.

| Dịch vụ | Trách nhiệm | Dữ liệu truy cập |
| --- | --- | --- |
| `api` trong `backend/` | Cung cấp API cho React, truy vấn danh mục và đánh giá, phân trang và ghép thông tin sản phẩm. | PostgreSQL với ba bảng `products`, `users` và `reviews` |
| `recommendation` trong `services/recommendation/` | Cung cấp hồ sơ, xếp hạng bằng một trong ba mô hình và trả lịch sử LightGCN. | Tệp mô hình và dữ liệu huấn luyện được gắn chỉ đọc |

## Giao tiếp giữa hai dịch vụ

Catalog API gọi các đường dẫn dưới đây bằng HTTP GET. Trình duyệt chỉ gọi các đường dẫn `/api/`.

| Yêu cầu từ giao diện | Yêu cầu nội bộ | Dữ liệu do dịch vụ khuyến nghị trả về |
| --- | --- | --- |
| `/api/auth/users` | `/v1/users?offset=0` | Tối đa 50 mã hồ sơ từ ánh xạ LightGCN, tổng số và vị trí trang sau. |
| `/api/recommendations` | `/v1/ranking?user_id=...&model=lightgcn` | Danh sách mã sản phẩm theo thứ tự của `lightgcn`, `sasrectext` hoặc `gru4rec`. |
| `/api/recommendations/history` | `/v1/history?user_id=...` | Mã sản phẩm đã tương tác trong tập huấn luyện LightGCN. |

Catalog API chọn các mã thuộc trang yêu cầu, sau đó truy vấn PostgreSQL theo `parent_asin`.
Các hàng danh mục gọi `/api/products` và độc lập với kết quả xếp hạng.

## Chạy và cập nhật khi phát triển

```powershell
docker compose --env-file backend/.env up -d --build --wait
# Chỉ cập nhật service khuyến nghị:
docker compose --env-file backend/.env up -d --build --no-deps recommendation
# Xem log từng service:
docker compose --env-file backend/.env logs --tail 50 api recommendation
```

API web: `http://127.0.0.1:8000/docs`. Service khuyến nghị:
`http://127.0.0.1:8001/docs`. Frontend chạy Vite như README.
Các cổng chỉ bind localhost. Endpoint nội bộ chưa có xác thực; khi triển khai
ngoài máy local, chỉ cho BFF truy cập service khuyến nghị qua mạng riêng.

Compose cấu hình URL nội bộ qua tên service. Khi chạy Python local, backend
đọc `backend/.env`, service khuyến nghị đọc `services/recommendation/.env`.
`RECOMMENDATION_SERVICE_TIMEOUT` mặc định 5 giây, không tự retry.
Thay toàn bộ artifact khi service đã dừng rồi khởi động lại để nạp bộ mới. Không sửa file artifact đang được mmap trong tiến trình chạy.

## Khởi động và xử lý lỗi

- Khi triển khai bằng `compose.prod.yaml`, Nginx đợi Catalog API đọc được sản phẩm và dịch vụ khuyến nghị trả lời `/health` sau khi nạp đủ ba mô hình.
- Nếu dịch vụ khuyến nghị mất kết nối khi website đang chạy, Catalog API trả HTTP 503 cho các yêu cầu hồ sơ, gợi ý và lịch sử. Người dùng vẫn duyệt được sản phẩm nếu PostgreSQL hoạt động.
- Nếu mã hồ sơ không có trong mô hình, dịch vụ trả `parent_asins: null` và Catalog API trả HTTP 404. Một trang vượt quá số kết quả của hồ sơ hợp lệ trả HTTP 200 với danh sách rỗng.
