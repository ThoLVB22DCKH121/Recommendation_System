# Hệ thống khuyến nghị sản phẩm

Website demo khám phá game và phụ kiện từ dữ liệu Amazon, sử dụng **LightGCN**
để gợi ý sản phẩm cho từng người dùng.

## Chức năng chính

- Tìm kiếm sản phẩm, lọc danh mục và xem chi tiết.
- Tự hiển thị khuyến nghị khi vào trang chủ.
- “Xem thêm gợi ý” mở trang Dành cho bạn, mỗi trang 24 sản phẩm; xem chi tiết rồi quay lại vẫn giữ trang đang xem.
- Chọn người dùng qua biểu tượng tài khoản ở góc phải; danh sách có cuộn và phân trang.
- Đăng nhập và đổi hồ sơ demo tại trang `/login`.
- Giao diện sáng/tối, hỗ trợ điện thoại.
- Thẻ ảnh ngang bo góc: 5 thẻ/hàng desktop, 2 trên tablet, 1 trên điện thoại. Rê chuột tự chuyển ảnh mỗi 1,5 giây; rời chuột về ảnh đầu. Cảm ứng và chế độ giảm chuyển động không tự chạy.

Trang chủ khách hiển thị các hàng danh mục từ catalog. Trang chủ đã đăng nhập hiển thị hàng Dành cho bạn, giữ nguyên thứ tự model; không chia khuyến nghị theo danh mục.
Bấm Đăng nhập ở góc trang → chọn user trong danh sách có cuộn → tự động về trang chủ để xem hàng Dành cho bạn. Muốn đổi user, bấm biểu tượng tài khoản để quay lại trang đăng nhập. Nút Đăng xuất xóa hồ sơ đã chọn và đưa về `/login`.
Chưa chọn hồ sơ: gọi API `/api/products` theo từng danh mục để duyệt sản phẩm.
Đã chọn hồ sơ: gọi API khuyến nghị theo model; có thể đổi sang hồ sơ khác.
Tạm thời chưa khuyến nghị cho hồ sơ ngoài mô hình.
Recommendations chỉ phân trang và ghép metadata theo parent_asin, không lọc theo danh mục/rating, không loại trùng hay xếp hạng lại kết quả service mô hình.
Model, metadata và API liên kết sản phẩm bằng `parent_asin`, không dùng `asin` của biến thể.
Mọi item của model có metadata; chỉ loại sản phẩm đã tương tác trong train. Phân trang trực tiếp theo thứ tự model.
“Xem tất cả” mở danh mục để duyệt sản phẩm.

API `/api/home` đóng gói 8 kết quả đầu từ recommendations thành hàng Dành cho bạn. Xem thêm dùng `/api/recommendations` với cùng thứ tự.

## Luồng sử dụng

```mermaid
flowchart TD
    A["Vào trang chủ"] --> B{"Đã chọn người dùng?"}
    B -->|Chưa| C["Xem danh sách sản phẩm theo danh mục"]
    B -->|Rồi| D["LightGCN gợi ý theo lịch sử"]
    C --> E["Chọn sản phẩm để xem chi tiết"]
    D --> E
    F["Đổi người dùng"] --> D
```

Khách mới duyệt danh sách sản phẩm qua API catalog. Khi chọn người dùng, hệ thống lấy
các sản phẩm phù hợp từ mô hình và loại những sản phẩm đã tương tác trong tập
train. Đăng nhập demo chỉ chọn hồ sơ từ dữ liệu Amazon và lưu trong tab hiện tại; không xác thực bằng mật khẩu.

## Công nghệ và thư mục

| Thành phần | Công nghệ | Thư mục |
| --- | --- | --- |
| Giao diện | React, TypeScript, Vite, Tailwind CSS | `frontend/` |
| Catalog API / BFF | FastAPI, HTTPX | `backend/app/` |
| Recommendation Service | FastAPI, NumPy, Redis | `services/recommendation/` |
| Dữ liệu sản phẩm | PostgreSQL | Cấu hình trong `compose.yaml` |
| Mô hình khuyến nghị | LightGCN, NumPy | `ml/artifacts/lightgcn/` |

Frontend chia theo chức năng trong `frontend/src/`:

- `session/`: đăng nhập demo, lưu hồ sơ và nút đổi user/đăng xuất.
- `home/`: trang chủ, banner và các hàng sản phẩm.
- `products/`: danh mục, chi tiết, thẻ sản phẩm và kiểu dữ liệu sản phẩm.
- `recommendations/`: trang danh sách khuyến nghị và kiểu dữ liệu trả về.
- `shared/`: hàm gọi API và hook tải dữ liệu dùng chung.

`frontend/tests/` chia test theo catalog, detail, home, recommendations, session và shell; `fixtures.ts` chứa dữ liệu và API giả lập dùng chung.

`backend/app/auth/` phục vụ cấu hình đăng nhập demo (`GET /api/auth/settings`) và danh sách hồ sơ (`GET /api/auth/users`). Việc chọn user/đăng xuất vẫn dùng sessionStorage; chưa có xác thực mật khẩu hoặc JWT.

Hai service triển khai độc lập và gọi nhau qua HTTP. Backend giữ PostgreSQL,
API cho frontend và việc ghép metadata; Recommendation Service giữ model,
mapping và Redis. Frontend vẫn chỉ gọi backend trên cổng 8000.

```mermaid
flowchart LR
    UI[React] --> API[Catalog API / BFF :8000]
    API --> DB[(PostgreSQL)]
    API -->|HTTP| REC[Recommendation Service :8001]
    REC --> R[(Redis)]
    REC --> A[Embedding + mapping + train]
```

## Chạy trên máy

Cần có Python, Node.js và Docker Desktop. Chạy các lệnh sau bằng PowerShell
tại thư mục gốc dự án.

**1. Khởi động các service**

Tạo `backend/.env` từ `.env.example` nếu chưa có, đặt `POSTGRES_PASSWORD` và
`RECOMMENDATION_DEMO_ENABLED=true` để chọn hồ sơ demo. Giữ nguyên file `.env` đã có.
Mở Docker Desktop rồi chạy:

```powershell
docker compose --env-file backend/.env up -d --build --wait
```

Compose chạy `api`, `recommendation`, `db`, `redis`. Volume PostgreSQL hiện tại
được giữ nguyên; chỉ service khuyến nghị được gắn artifact ở chế độ chỉ đọc.
Không chạy thêm Uvicorn local trên cùng cổng khi đang dùng Compose.

**2. Mở terminal khác để chạy giao diện**

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Truy cập **http://127.0.0.1:5173**. Tài liệu API: http://127.0.0.1:8000/docs.

Docker tự chạy `backend/schema.sql` khi khởi tạo volume PostgreSQL mới.
Schema tạo ba bảng `products`, `users`, `reviews`, cùng khóa ngoại và index.
Database local đã nạp 2.766.656 user và 4.624.614 review ngày 04/12/2026.
Một dòng có `helpful_vote = -1` bị loại; không có review thiếu sản phẩm tương ứng.
Volume đã có dữ liệu không tự chạy lại script khởi tạo. Đổi quy tắc phân nhóm cần
cập nhật biểu thức cột trong database hiện có. Đổi `.env` cần khởi động lại API.

**Dữ liệu cần có:** PostgreSQL phải có bảng `products` và dữ liệu sản phẩm.
Metadata lớn không được lưu trên Git. Hiện thiếu `backend/import_products.py`,
nên bản clone mới chưa có công cụ nhập dữ liệu; cần khôi phục công cụ này hoặc
khôi phục cơ sở dữ liệu đã có. Giữ đầy đủ bộ tệp mô hình trong `ml/artifacts/lightgcn/`.

## Chạy Python local và kiểm thử

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e './backend[dev]' -e './services/recommendation[dev]'
```

Dừng hai container `api`, `recommendation` nếu đang chạy. Tạo
`services/recommendation/.env` từ `.env.example` nếu chưa có; khởi động `db`, `redis`.
Mở hai terminal tại gốc repo:

```powershell
.\.venv\Scripts\python -m uvicorn recommender.main:app --port 8001
# Terminal khác:
.\.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000
```

## Nhập review

Sau khi PostgreSQL có dữ liệu sản phẩm, chạy tại thư mục gốc:

```powershell
.\.venv\Scripts\python -m backend.import_reviews
```

Lệnh đọc `ml/metadata/Video_Games.jsonl` từng dòng, nhập theo lô 5.000 dòng nguồn.
Chỉ thêm review có `parent_asin` tồn tại; tự thêm `user_id` tương ứng.
Khóa nguồn là SHA-256 file kết hợp số dòng, nên chạy lại cùng file không nhân đôi review.
Review cùng user/sản phẩm ở các dòng khác nhau vẫn được giữ.

Báo cáo nằm trong `work/review-import/<thời điểm chạy>/`: `summary.json` chứa thống kê,
`rejected.jsonl` ghi số dòng và lý do không nhập. Không chỉnh file nguồn khi đang nhập.
Các lô đã commit được giữ nếu bị gián đoạn; chạy lại để tiếp tục an toàn.
Importer không sửa thống kê sản phẩm hoặc artifact LightGCN.

## Cache khuyến nghị bằng Redis

Redis thuộc Recommendation Service. Compose đã cấu hình kết nối nội bộ.
Khi chạy Python local, cấu hình `REDIS_URL` trong `services/recommendation/.env`;
để trống để tắt cache. Backend chỉ cần `RECOMMENDATION_SERVICE_URL` và timeout HTTP.

Trang chủ và phân trang dùng chung danh sách `parent_asin` đã xếp hạng theo user.
TTL mặc định 1.800 giây (`RECOMMENDATION_CACHE_TTL`); timeout Redis 0,2 giây
(`REDIS_TIMEOUT_SECONDS`). Cache miss hoặc Redis lỗi thì tính từ model.
Thông tin sản phẩm vẫn đọc từ PostgreSQL; không cache toàn bộ response.

Key gồm phiên bản cách xếp hạng, SHA-256 của bộ artifact và user ID. Thay artifact
khi service khuyến nghị đã dừng rồi khởi động lại service này để nạp model và dùng key mới. Key cũ tự hết hạn.
Redis local giới hạn cache 256 MB, loại key theo `allkeys-lru`, không lưu bền;
chỉ mở cổng trên localhost. Production dùng mạng riêng, không công khai Redis.
Nhiều request miss cùng lúc có thể tính trùng; chưa có khóa phân tán.

## Kiểm tra

Trong `frontend/`:

```powershell
npm.cmd run build
npm.cmd test
```

Tại thư mục gốc:

```powershell
.\.venv\Scripts\python -m pytest backend/tests
.\.venv\Scripts\python -m pytest services/recommendation/tests
```

Kiểm thử PostgreSQL cần `TEST_DATABASE_URL`; dữ liệu thử nằm trong bảng tạm.
Kiểm thử importer sản phẩm được đánh dấu bỏ qua vì hiện thiếu công cụ nhập dữ liệu.

## Phạm vi demo

Chưa có thanh toán, đăng nhập xác thực hoặc cập nhật mô hình theo lượt xem mới.
Khi đưa website lên môi trường công khai, tắt `RECOMMENDATION_DEMO_ENABLED`.

## Tài liệu thiết kế

[Kiến trúc microservices và vận hành](docs/MICROSERVICES.md).

[Xem phân tích và thiết kế hệ thống](docs/PHAN_TICH_THIET_KE_HE_THONG.md): nghiệp vụ, kiến trúc, dữ liệu, API, sơ đồ luồng và các phần chưa hoàn thiện.

[Sơ đồ luồng API](docs/LUONG_API.md): thời điểm gọi và vai trò của từng endpoint.

[Phân tích cơ sở dữ liệu](docs/PHAN_TICH_CO_SO_DU_LIEU.md): thiết kế products, users, reviews và trạng thái nhập dữ liệu.
