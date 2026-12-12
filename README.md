# Hệ thống khuyến nghị sản phẩm

Website demo khám phá game và phụ kiện từ dữ liệu Amazon, sử dụng **LightGCN, SASRecText và GRU4Rec-style**
để gợi ý sản phẩm cho từng người dùng.

## Chức năng chính

- Tìm kiếm sản phẩm, lọc danh mục và xem chi tiết.
- Tự hiển thị khuyến nghị khi vào trang chủ; user đã đăng nhập có nút đổi LightGCN/SASRecText/GRU4Rec-style.
- “Xem thêm gợi ý” mở trang Dành cho bạn, mỗi trang 24 sản phẩm; xem chi tiết rồi quay lại vẫn giữ trang đang xem.
- Hàng “Lịch sử tương tác” nằm ngay dưới Dành cho bạn, lấy từ tập train LightGCN và giữ nguyên khi đổi mô hình. “Xem tất cả” mở `/history`, 10 sản phẩm/trang, 5 thẻ/hàng desktop; cũng truy cập được từ trang tài khoản.
- Chọn người dùng qua biểu tượng tài khoản ở góc phải; danh sách có cuộn và phân trang.
- Đăng nhập và đổi hồ sơ demo tại trang `/login`.
- Giao diện sáng với tông xanh–đồng, hỗ trợ điện thoại.
- Thẻ ảnh ngang bo góc: 5 thẻ/hàng desktop, 2 trên tablet, 1 trên điện thoại. Rê chuột tự chuyển ảnh mỗi 1,5 giây; rời chuột về ảnh đầu. Cảm ứng và chế độ giảm chuyển động không tự chạy.

Trang chủ khách hiển thị các hàng danh mục từ catalog. Trang chủ đã đăng nhập giữ các hàng danh mục và thêm hàng Dành cho bạn, giữ nguyên thứ tự model; không chia khuyến nghị theo danh mục.
Bấm Đăng nhập ở góc trang → chọn user trong danh sách có cuộn → tự động về trang chủ để xem hàng Dành cho bạn. Muốn đổi user, đăng xuất rồi chọn hồ sơ khác trên trang đăng nhập. Nút Đăng xuất xóa hồ sơ đã chọn và đưa về `/login`.
Chưa chọn hồ sơ: gọi API `/api/products` theo từng danh mục để duyệt sản phẩm.
Đã chọn hồ sơ: gọi API khuyến nghị theo model; có thể đổi sang hồ sơ khác.
Tạm thời chưa khuyến nghị cho hồ sơ ngoài mô hình.
Recommendations chỉ phân trang và ghép metadata theo parent_asin, không lọc theo danh mục/rating, không loại trùng hay xếp hạng lại kết quả service mô hình.
Model, metadata và API liên kết sản phẩm bằng `parent_asin`, không dùng `asin` của biến thể.
Mọi item của ba model có metadata. LightGCN loại tương tác train; SASRecText giữ chính sách checkpoint (`exclude_history=False`); GRU4Rec-style cũng giữ item đã tương tác. Phân trang trực tiếp theo thứ tự model đã chọn.
“Xem tất cả” mở danh mục để duyệt sản phẩm.

Trang chủ gọi `/api/recommendations?user_id=...&model=lightgcn&limit=8&page=1` để hiển thị Dành cho bạn. Xem thêm dùng cùng API và giữ nguyên thứ tự.

## Luồng sử dụng

```mermaid
flowchart TD
    A["Vào trang chủ"] --> B{"Đã chọn người dùng?"}
    A --> C["Xem danh sách sản phẩm theo danh mục"]
    B -->|Rồi| D["Chọn LightGCN, SASRecText hoặc GRU4Rec-style"]
    C --> E["Chọn sản phẩm để xem chi tiết"]
    D --> E
    F["Đổi người dùng"] --> D
```

Khách mới duyệt danh sách sản phẩm qua API catalog. Khi chọn người dùng, hệ thống lấy
các sản phẩm phù hợp từ mô hình đã chọn, giữ chính sách lịch sử của từng mô hình. Đăng nhập demo chỉ chọn hồ sơ từ dữ liệu Amazon và lưu trong tab hiện tại; không xác thực bằng mật khẩu.

## Công nghệ và thư mục

| Thành phần | Công nghệ | Thư mục |
| --- | --- | --- |
| Giao diện | React, TypeScript, Vite, Tailwind CSS | `frontend/` |
| Catalog API / BFF | FastAPI, HTTPX | `backend/app/` |
| Recommendation Service | FastAPI, NumPy, PyTorch CPU | `services/recommendation/` |
| Dữ liệu sản phẩm | PostgreSQL | Cấu hình trong `compose.yaml` |
| Mô hình khuyến nghị | LightGCN, SASRecText + BLaIR, GRU4Rec-style | `ml/artifacts/` |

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
và mapping. Frontend vẫn chỉ gọi backend trên cổng 8000.

```mermaid
flowchart LR
    UI[React] --> API[Catalog API / BFF :8000]
    API --> DB[(PostgreSQL)]
    API -->|HTTP| REC[Recommendation Service :8001]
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

Compose chạy `api`, `recommendation`, `db`. Volume PostgreSQL hiện tại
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
khôi phục cơ sở dữ liệu đã có. Giữ đầy đủ bộ tệp LightGCN trong `ml/artifacts/lightgcn/` và `best.pt`, `histories.json` trong `ml/artifacts/sasrectext/`. GRU4Rec-style cần `best_model.pt`, `item_mapping.json`, `data_config.json`, `train.parquet` trong `ml/artifacts/gru4rec-style/`. History được dựng từ train, gồm target cuối đã quan sát, tối đa 50 item. SASRecText không dùng `observed_histories.json` khi phục vụ. Hai file history/checkpoint phải cùng phiên bản. Catalog hiện có 25.612 sản phẩm sau khi bổ sung 85 metadata cho SASRecText.

## Chạy Python local và kiểm thử

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python -m pip install -e './backend[dev]' -e './services/recommendation[dev]'
```

Dừng hai container `api`, `recommendation` nếu đang chạy. Tạo
`services/recommendation/.env` từ `.env.example` nếu chưa có; khởi động `db`.
Mở hai terminal tại gốc repo:

```powershell
.\.venv\Scripts\python -m uvicorn recommender.main:app --port 8001
# Terminal khác:
.\.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000
```

## Dữ liệu review

Dữ liệu đã nhập nằm trong bảng `reviews`, định danh bằng `review_id`.
Script `backend/import_reviews.py` hiện đã bị xóa. Bảng không còn khóa chống nhập lại dòng nguồn;
nhập lại cùng dữ liệu có thể tạo review trùng. Các báo cáo import cũ nằm trong `work/review-import/`.

## Tính khuyến nghị

Service nạp ba mô hình cùng mapping và lịch sử train một lần vào bộ nhớ. SASRecText dùng kiến trúc từ notebook, vector BLaIR trong checkpoint và bảng ứng viên sau adaptor tính sẵn ở chế độ eval. Mỗi request
xếp hạng lại bằng model; không lưu kết quả theo user. Backend chỉ phân trang và
ghép metadata từ PostgreSQL, giữ nguyên thứ tự trả về.
Thay artifact khi service đã dừng, rồi khởi động lại để nạp bộ mới.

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
