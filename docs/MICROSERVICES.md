# Kiến trúc microservices

Hệ thống có hai service triển khai độc lập. React giữ nguyên API hiện có.

| Service | Trách nhiệm | Dữ liệu sở hữu |
|---|---|---|
| `api` — `backend/` | Catalog, hồ sơ demo phía web, ghép metadata, phân trang, dựng trang chủ | PostgreSQL: products/users/reviews |
| `recommendation` — `services/recommendation/` | Xếp hạng LightGCN, loại train, danh sách hồ sơ trong mapping | Artifact chỉ đọc và Redis |

Service khuyến nghị không nhận thông tin kết nối PostgreSQL. Backend không cài
NumPy/PyArrow/Redis và không gắn artifact. Hai bên chỉ trao đổi qua HTTP;
không import mã nguồn của nhau. Mỗi bên có Dockerfile, dependency và test riêng.

```mermaid
flowchart LR
    UI[React] --> BFF[Catalog API / BFF]
    BFF --> PG[(PostgreSQL)]
    BFF -->|HTTP nội bộ| REC[Recommendation Service]
    REC --> CACHE[(Redis)]
    REC --> FILES[Embedding + mapping + train]
```

## API nội bộ

- `GET /health`: readiness sau khi model đã nạp thành công.
- `GET /v1/users?offset=0`: tối đa 50 ID trong mapping, `total`, `next_offset`.
- `GET /v1/ranking?user_id=...`: `{ "parent_asins": [...] }`, thứ tự giảm dần
  theo model và đã loại tương tác train. ID lạ trả `parent_asins: null`.

BFF lấy toàn bộ thứ tự để dựng các hàng danh mục; danh sách phân trang cắt ID
trước khi truy vấn metadata. Mọi item mô hình có metadata, không bù item khác.
Khách chỉ gọi catalog. Bộ chọn demo không dùng toàn bộ user mới nhập vào DB.

## Chạy và cập nhật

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
Thay toàn bộ artifact khi service đã dừng rồi khởi động lại; hash bộ artifact
tạo key Redis mới. Không sửa file artifact đang được mmap trong tiến trình chạy.

## Khi một service lỗi

- Recommendation Service lỗi/timeout: BFF trả 503 cho khuyến nghị và danh sách
  hồ sơ; catalog vẫn hoạt động, không tự tạo khuyến nghị thay thế.
- Redis lỗi: service tự tính lại bằng LightGCN; cache không phải dữ liệu gốc.
- Artifact thiếu/sai: service không sẵn sàng; backend vẫn khởi động độc lập.
- Service khuyến nghị phục hồi: request mới từ BFF hoạt động lại, không cần restart BFF.

Chưa tách tài khoản/review thành service vì chưa có nghiệp vụ API tương ứng.
Chưa bổ sung message broker, Kubernetes, service discovery hay gateway riêng.
