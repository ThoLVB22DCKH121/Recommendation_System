# Phân tích và thiết kế hệ thống khuyến nghị sản phẩm

> Cập nhật luồng hiện tại: `/api/home` chỉ đóng gói trang đầu từ recommendations; đã bỏ chia khuyến nghị theo danh mục và `home/repository.py`. Các mô tả chia hàng theo nhóm bên dưới là thiết kế cũ. Xem [luồng API hiện tại](LUONG_API.md).

> Kiến trúc triển khai đã tách Catalog API/BFF và Recommendation Service. Xem [MICROSERVICES.md](MICROSERVICES.md) để biết ranh giới service, cấu hình và cách chạy hiện tại.

> Đối chiếu kiến trúc triển khai ngày 04/12/2026. Tài liệu mô tả hệ thống đang có; các yêu cầu chưa thực hiện được ghi riêng tại mục 9.

## 1. Mục tiêu và phạm vi

Xây dựng website khám phá game và phụ kiện từ dữ liệu Amazon, tích hợp kết quả mô hình LightGCN để đề xuất sản phẩm cho từng hồ sơ người dùng.

Website có hai chế độ độc lập:

- **Khách:** tìm kiếm, duyệt danh mục và xem chi tiết sản phẩm bằng API catalog.
- **Hồ sơ demo:** chọn một `user_id` có sẵn trong dữ liệu, xem sản phẩm theo thứ tự mô hình.

Việc chọn hồ sơ không phải đăng nhập xác thực. Website chưa có giỏ hàng, đơn hàng, thanh toán, đăng ký tài khoản hay ghi nhận lượt xem để huấn luyện lại model.

### Tác nhân

| Tác nhân | Vai trò |
|---|---|
| Người truy cập | Duyệt sản phẩm; chọn hoặc đổi hồ sơ demo |
| Người vận hành | Chuẩn bị PostgreSQL, cấu hình backend và cung cấp bộ artifact mô hình |

Người vận hành thao tác ngoài website; hiện không có trang quản trị.

## 2. Yêu cầu nghiệp vụ

| Mã | Yêu cầu | Hành vi |
|---|---|---|
| NV01 | Duyệt khi chưa chọn hồ sơ | Mỗi nhóm có sản phẩm là một hàng, tối đa 8 sản phẩm |
| NV02 | Tìm kiếm và lọc | Tìm theo tên, lọc `main_category` hoặc nhóm hiển thị; có phân trang |
| NV03 | Xem chi tiết | Lấy sản phẩm bằng `parent_asin`; hiển thị ảnh, giá, mô tả và thông số có dữ liệu |
| NV04 | Chọn hồ sơ | Menu tài khoản có danh sách cuộn, chuyển trang, tối đa 50 ID mỗi lần tải |
| NV05 | Khuyến nghị cá nhân | Tự tải khi chọn hồ sơ; có hàng “Dành cho bạn” và các hàng danh mục |
| NV06 | Giữ thứ tự model | Không xếp lại bằng rating và không bổ sung sản phẩm phổ biến vào khuyến nghị |
| NV07 | Đổi hồ sơ | Tải lại dữ liệu theo hồ sơ mới; giữ lựa chọn trong sessionStorage |
| NV08 | Xem tiếp | Danh sách 24 sản phẩm/trang; 5 cột desktop, 2 cột tablet, 1 cột điện thoại |
| NV09 | Giá và đánh giá | Giá định dạng USD; thẻ giữ điểm sao, thay số lượt đánh giá bằng giá; thiếu giá ghi “Chưa có giá” |
| NV10 | Xem tất cả khuyến nghị theo nhóm | Phải lọc danh sách model theo nhóm, giữ thứ tự rồi phân trang; **chưa hoàn thành** |

### Quy tắc dữ liệu

1. `parent_asin` là khóa nối model, PostgreSQL và API. Không dùng `asin` của biến thể.
2. `user_id` chỉ định hồ sơ demo; không có thông tin nhân khẩu học để cá nhân hóa.
3. Khuyến nghị loại sản phẩm đã tương tác trong **train**. Không đọc validation/test khi phục vụ API.
4. Cắt trang theo thứ tự model rồi lấy metadata từ PostgreSQL; mọi item mô hình có metadata.
5. Hồ sơ không có trong model nhận kết quả rỗng; không thay bằng danh sách phổ biến.
6. Các hàng chọn độc lập: cùng sản phẩm được phép xuất hiện ở “Dành cho bạn” và hàng danh mục.
7. Catalog hiện sắp xếp ổn định theo `parent_asin`; không lọc bằng ngưỡng sao, số đánh giá hoặc ảnh.

## 3. Kiến trúc tổng thể

Hệ thống tách hai service FastAPI độc lập: Catalog API/BFF sở hữu PostgreSQL,
Recommendation Service sở hữu model và Redis. Frontend chỉ gọi BFF; BFF gọi
service khuyến nghị qua HTTP nội bộ với timeout, không nạp artifact.

```mermaid
flowchart LR
    U[Người truy cập] --> UI[React + TypeScript]
    UI --> BFF[Catalog API / BFF]
    BFF --> DB[(PostgreSQL)]
    BFF -->|HTTP| REC[Recommendation Service]
    REC --> CACHE[(Redis)]
    REC --> A[Embedding, mapping và train interactions]
```

| Thành phần | Trách nhiệm | Mã nguồn |
|---|---|---|
| Khung giao diện | Routing, header, tìm kiếm, theme | `frontend/src/App.tsx` |
| Hồ sơ demo | State, menu tài khoản, sessionStorage | `frontend/src/session/DemoProfile.tsx` |
| Catalog cho khách | Gọi API sản phẩm theo từng nhóm | `frontend/src/home/CatalogHome.tsx` |
| Trang chủ cá nhân | Nhận các hàng model từ API | `frontend/src/home/HomePage.tsx` |
| Danh sách và chi tiết | Bộ lọc, phân trang, thẻ và gallery | `frontend/src/products/` |
| `core/` | Cấu hình, connection pool, lỗi chung | `backend/app/core/` |
| `products/` | Truy vấn catalog và trình bày metadata | `backend/app/products/` |
| `recommendations/` phía BFF | Gọi HTTP lấy thứ tự và ghép catalog | `backend/app/recommendations/` |
| Recommendation Service | Nạp artifact, tính điểm và cache Redis | `services/recommendation/recommender/` |
| `home/` | Ghép kết quả model thành các hàng | `backend/app/home/` |

Router kiểm tra tham số và trả HTTP response. Repository chứa SQL. Service điều phối dữ liệu và model. Các hàm trong `home/sections.py` chọn sản phẩm cho hàng mà không truy cập DB.

## 4. Thiết kế dữ liệu

[Xem phân tích cơ sở dữ liệu và đề xuất users/reviews](PHAN_TICH_CO_SO_DU_LIEU.md). Hai bảng đã được tạo và nạp dữ liệu ngày 04/12/2026: 2.766.656 user, 4.624.614 review. Chưa bổ sung API review.

### 4.1. PostgreSQL

Có ba bảng `products`, `users`, `reviews`; cả ba đã có dữ liệu. Schema được định nghĩa trong [schema.sql](../backend/schema.sql).

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `parent_asin` | TEXT, khóa chính | Định danh sản phẩm dùng xuyên suốt hệ thống |
| `title`, `store`, `main_category` | TEXT | Tên, cửa hàng và danh mục gốc |
| `average_rating` | NUMERIC(3,2) | Điểm từ 0 đến 5 |
| `rating_number` | INTEGER | Số lượt đánh giá, không âm |
| `price` | NUMERIC, có thể NULL | Giá không âm; frontend trình bày theo USD |
| `categories` | JSONB array | Đường dẫn/nhãn danh mục từ metadata |
| `features`, `description`, `images` | JSONB array | Đặc điểm, mô tả và các ảnh |
| `details` | JSONB object | Thông số sản phẩm |
| `catalog_group` | TEXT, generated stored | Nhóm hiển thị được suy ra từ metadata |

Phân biệt ba khái niệm: `main_category` là danh mục gốc; `categories` chứa nhãn phân cấp; `catalog_group` là nhóm dùng để dựng các hàng trên website.

Có 9 nhóm: Switch, PlayStation, Xbox, PC, tay cầm, tai nghe, bàn phím/chuột, VR và hệ máy cũ. Metadata không khớp quy tắc có nhóm NULL; sản phẩm đó vẫn có thể xuất hiện trong catalog chung hoặc “Dành cho bạn”, nhưng không có hàng nhóm riêng.

Cột nhóm tự cập nhật khi metadata thay đổi. Index `(catalog_group, parent_asin)` hỗ trợ lọc nhóm và phân trang. Không còn `quality_score`, `home_eligible` hoặc file `migrate_catalog.py`.

### 4.2. Artifact mô hình

| File | Nội dung |
|---|---|
| `user_emb.npy` | Ma trận embedding người dùng, kích thước U × D |
| `item_emb.npy` | Ma trận embedding sản phẩm, kích thước I × D |
| `user_mapping.parquet` | Ánh xạ `user_idx ↔ user_id` |
| `item_mapping.parquet` | Ánh xạ `item_idx ↔ parent_asin` |
| `train_interactions.parquet` | Cặp `user_idx, item_idx` đã tương tác |
| `config.json` | Loại model, số user/item và số chiều embedding |

Các file trong `ml/artifacts/lightgcn/` phải thuộc cùng một phiên bản. Loader kiểm tra kích thước, giá trị hữu hạn và tính hợp lệ của mapping. Mapping dùng cột chỉ số rõ ràng, không suy ra chỉ số embedding từ thứ tự hàng Parquet.

```mermaid
flowchart LR
    UID["user_id"] --> UM["user_mapping"]
    UM --> UE["Vector người dùng"]
    IE["item_emb"] --> SCORE["Tích vô hướng và xếp hạng"]
    UE --> SCORE
    TRAIN["train_interactions"] -->|"Loại item đã thấy"| SCORE
    SCORE --> IM["item_idx → parent_asin"]
    IM --> JOIN["Ghép products bằng parent_asin"]
    JOIN --> OUT["Thông tin sản phẩm theo thứ tự model"]
```

Đây là quan hệ logic giữa file và database, không phải các bảng có khóa ngoại trong PostgreSQL. Bảng `users` chỉ lưu định danh hồ sơ, không phải tài khoản xác thực. Chưa có bảng lưu điểm khuyến nghị.

## 5. Luồng xử lý

### 5.1. Khách duyệt sản phẩm

1. Frontend đọc cấu hình demo.
2. Chưa có hồ sơ: `CatalogHome` gọi `GET /api/products?group=...&page_size=8` cho từng nhóm.
3. Backend lọc nhóm, lấy tổng số và trang sản phẩm từ PostgreSQL.
4. Frontend hiển thị các hàng có dữ liệu; mỗi hàng xử lý lỗi và thử lại độc lập.
5. “Xem tất cả” mở catalog theo nhóm; chọn sản phẩm mở chi tiết.

Hiện có tối đa 9 request danh sách cho 9 nhóm. Luồng này không gọi API khuyến nghị trang chủ và không cần tính điểm model.

### 5.2. Chọn hồ sơ và nhận khuyến nghị

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as React
    participant API as FastAPI
    participant M as Recommendation Service
    participant DB as PostgreSQL
    U->>UI: Chọn user_id trong menu
    UI->>UI: Lưu hồ sơ vào sessionStorage
    UI->>API: GET /api/home?user_id=...
    API->>M: HTTP GET /v1/ranking
    M->>M: Tính điểm, loại train, sắp giảm dần
    M-->>API: Danh sách parent_asin
    API->>DB: Ghép metadata, giữ vị trí model
    DB-->>API: Ứng viên theo từng nhóm
    API->>API: Dựng hàng Dành cho bạn và danh mục
    API-->>UI: sections và reason
    UI-->>U: Hiển thị các hàng
```

Điểm của người dùng u với sản phẩm i:

```text
score(u, i) = tổng theo d của user_embedding[u, d] × item_embedding[i, d]
```

Server chỉ thực hiện suy luận từ embedding đã huấn luyện, không huấn luyện lại LightGCN khi có request. Các bước cụ thể:

- Tra `user_id`; ID lạ trả trạng thái `unknown_user`.
- Tính điểm bằng tích vô hướng; không chuẩn hóa cosine.
- Đặt điểm item đã thấy trong train thành âm vô cùng để loại bỏ.
- Xếp giảm dần; bằng điểm thì giữ thứ tự chỉ số item.
- Ghép metadata bằng `parent_asin`, giữ vị trí model.
- Trang chủ lấy tối đa 8 ứng viên mỗi nhóm, rồi dựng hàng cá nhân và từng hàng danh mục.
- Nhóm có sản phẩm xuất hiện theo thứ tự khai báo; **sản phẩm trong mỗi hàng** theo thứ tự model.

### 5.3. Phân trang và điều hướng

- “Xem thêm gợi ý” mở `/recommendations`, gọi API với `limit=24`.
- API ghép metadata trước, sau đó áp dụng offset/limit theo thứ tự model; đọc thêm một item để tính `has_more`.
- Chi tiết dùng `parent_asin`; navigation state lưu đường dẫn quay lại.
- Đổi hồ sơ trên trang khuyến nghị đưa về trang đầu. Giao diện chỉ cho chọn/đổi hồ sơ, không có nút đăng xuất.
- **Ngoại lệ hiện tại:** “Xem tất cả” ở hàng danh mục cá nhân vẫn mở `/explore?group=...`; xem mục 9.

## 6. Thiết kế API

[Xem sơ đồ luồng gọi API từ giao diện và xử lý backend](LUONG_API.md).

Tất cả endpoint dưới đây dùng GET; hợp đồng đầy đủ có tại `/docs` khi chạy FastAPI.

| Endpoint | Tham số chính | Kết quả |
|---|---|---|
| `/api/products` | `q, category, group, page, page_size` | `items, page, page_size, total, total_pages` |
| `/api/products/categories` | Không | Danh sách `main_category` từ DB |
| `/api/products/{parent_asin}` | Khóa sản phẩm | Thông tin chi tiết |
| `/api/auth/settings` | Không | `enabled` |
| `/api/auth/users` | `offset` | `users, total, next_offset` |
| `/api/home` | `user_id` | `sections, reason` |
| `/api/recommendations` | `user_id, page, limit` | `items, strategy, reason, has_more` |

Catalog cho phép `page_size` từ 1–100; khuyến nghị cho phép `limit` từ 1–50. Giao diện dùng 8 item/hàng và 24 item/trang.

`reason` phân biệt `guest`, `known_user`, `unknown_user`. Khách hoặc ID lạ nhận danh sách khuyến nghị rỗng; `strategy=null`. Hồ sơ hợp lệ dùng `strategy=lightgcn`.

Mã lỗi chính: 404 khi sản phẩm không tồn tại; 422 khi tham số sai; 403 khi gọi chức năng hồ sơ bị tắt; 503 khi DB hoặc model không sẵn sàng. Chi tiết lỗi nội bộ được ghi log thay vì trả cho trình duyệt.

## 7. Lưu trữ, hiệu năng và triển khai

| Nơi lưu | Dữ liệu |
|---|---|
| PostgreSQL | Metadata sản phẩm và nhóm suy ra |
| Ổ đĩa | Embedding, mapping và tương tác train |
| Bộ nhớ backend | Model được cache theo tiến trình Recommendation Service |
| sessionStorage | Hồ sơ demo đang chọn trong phiên trình duyệt |
| localStorage | Lựa chọn giao diện sáng/tối |

**Redis tùy chọn đã cache danh sách xếp hạng theo user và phiên bản artifact**, dùng chung cho trang chủ và phân trang. TTL mặc định 30 phút; cache miss hoặc Redis lỗi thì tính lại. Metadata vẫn lấy từ PostgreSQL. `lru_cache` giữ model trong tiến trình Recommendation Service; Redis chia sẻ kết quả giữa các worker. Backend gọi service qua HTTP.

Backend dùng Psycopg connection pool, trả kết nối sau request, rollback khi lỗi. Truy vấn dùng tham số, tìm kiếm xử lý ký tự wildcard như ký tự thông thường. Chưa có số đo tải đồng thời để kết luận khả năng phục vụ production.

Môi trường hiện tại: Vite ở cổng 5173 proxy `/api` tới FastAPI cổng 8000; PostgreSQL chạy trong Docker, cổng 5432 bind vào localhost. Compose gắn `schema.sql` vào thư mục khởi tạo PostgreSQL; script chỉ tự chạy với volume mới.

Triển khai công khai chưa được xác nhận. Hồ sơ demo không có cơ chế phân quyền và không nên được coi là tài khoản thật. Hướng dẫn cấu hình và chạy nằm trong [README](../README.md).

## 8. Kiểm thử và tiêu chí nghiệm thu

| Nhóm | Điều cần xác minh |
|---|---|
| Catalog | Tìm kiếm, lọc đúng nhóm, phân trang ổn định; sản phẩm ít sao/thiếu ảnh vẫn được duyệt |
| Mapping | Dùng đúng `parent_asin` ngay cả khi dữ liệu có cột `asin` khác giá trị |
| Model | Đúng kích thước, đúng mapping, thứ tự điểm và loại train; không đọc validation/test |
| Khuyến nghị | Không trộn phổ biến; phân trang trực tiếp theo thứ tự model |
| Giao diện | Khách gọi catalog; chọn hồ sơ gọi model; đổi hồ sơ tải lại kết quả |
| Trình bày | USD, giá thiếu, ảnh lỗi, sáng/tối và bố cục 5/2/1 cột |
| Database | Schema tạo trực tiếp; nhóm tự cập nhật; không còn cột chất lượng cũ |

Backend dùng pytest và bảng tạm PostgreSQL; frontend dùng Playwright với API fixture. Kiểm thử dữ liệu thật cần được thực hiện riêng vì fixture không chứng minh model và catalog thực tế khớp nhau.

Lần kiểm tra gần nhất ghi nhận 32 test backend đạt, 1 test import bỏ qua do thiếu importer. Build frontend đạt; test giữ từ khóa tìm kiếm sau reload còn lỗi đã biết. Đây là trạng thái kiểm tra đã ghi nhận, không phải kết quả chạy mới khi viết tài liệu.

## 9. Phần chưa hoàn thiện và hướng xử lý

| Hạng mục | Hiện trạng | Hướng xử lý |
|---|---|---|
| Xem tất cả khuyến nghị theo nhóm | Chuyển sang catalog và mất thứ tự model | API khuyến nghị cần nhận bộ lọc nhóm; ghép metadata, lọc nhóm, giữ thứ tự rồi phân trang |
| Khởi tạo dữ liệu mới | Thiếu `backend/import_products.py`; schema không nhập metadata | Khôi phục importer trước khi bàn giao bản chạy từ database rỗng |
| Tìm kiếm sau reload | Test còn ghi nhận ô tìm kiếm mất từ khóa | Đồng bộ giá trị ô nhập với tham số URL |
| Cache kết quả model | Đã triển khai, bật qua REDIS_URL | Cache parent_asin theo user và phiên bản artifact; TTL 30 phút, Redis lỗi thì tính lại |
| Khách mới/ID ngoài model | Chưa khuyến nghị; khách vẫn duyệt catalog | Giữ phạm vi hiện tại, chưa thêm cold-start |
| Vận hành production | Chưa kiểm chứng tải và triển khai | Kiểm tra tải, cấu hình phục vụ frontend, HTTPS, quản lý artifact và log trước khi công khai |

Không có thay đổi chức năng nào được thực hiện trong lần viết tài liệu này.

## 10. Mã nguồn đối chiếu

- [Schema sản phẩm](../backend/schema.sql)
- [Truy vấn catalog](../backend/app/products/repository.py)
- [Nạp model và tính điểm](../backend/app/recommendations/service.py)
- [Truy vấn danh sách khuyến nghị](../backend/app/recommendations/repository.py)
- [Điều phối trang chủ](../backend/app/home/service.py)
- [Chọn các hàng sản phẩm](../backend/app/home/sections.py)
- [Trang chủ cho khách](../frontend/src/home/CatalogHome.tsx)
- [Trang chủ theo hồ sơ](../frontend/src/home/HomePage.tsx)
