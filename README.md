# Hệ thống khuyến nghị sản phẩm

Website giúp người dùng khám phá trò chơi và phụ kiện trong bộ dữ liệu Amazon Video Games.
Với cùng một hồ sơ, người dùng có thể so sánh gợi ý của **LightGCN, SASRecText và GRU4Rec-style**
với các sản phẩm đã tương tác trong tập huấn luyện.

## Kiến trúc hệ thống

Hệ thống gồm **hai dịch vụ FastAPI** giao tiếp qua HTTP. Catalog API tổng hợp dữ liệu cho giao diện React,
còn dịch vụ khuyến nghị tính điểm và xếp hạng sản phẩm. Cả ba mô hình trả về cùng một dạng kết quả
là danh sách mã sản phẩm `parent_asin` theo thứ hạng. Nhờ đó, người dùng có thể đổi mô hình
và so sánh kết quả trên cùng một giao diện.

| Thành phần | Trách nhiệm | Mã nguồn |
| --- | --- | --- |
| Giao diện React | Hiển thị danh mục, cho phép chọn hồ sơ, đổi mô hình và đối chiếu gợi ý với lịch sử tương tác. | [frontend](frontend/) |
| Catalog API | Kiểm tra tham số, truy vấn sản phẩm và đánh giá, phân trang và ghép thông tin sản phẩm theo thứ tự mô hình. | [backend/app](backend/app/) |
| Dịch vụ khuyến nghị | Nạp ba mô hình, cung cấp hồ sơ, tính thứ hạng và trả lịch sử tương tác. Dịch vụ chỉ trao đổi mã định danh với Catalog API. | [recommender](services/recommendation/recommender/) |
| PostgreSQL | Lưu sản phẩm trong `products`, người đánh giá trong `users` và các đánh giá trong `reviews`. | [schema.sql](backend/schema.sql) |

### Luồng tạo khuyến nghị

Khách truy cập có thể tìm kiếm, lọc danh mục và đọc đánh giá. Trang chủ gọi `GET /api/products`
riêng cho từng nhóm sản phẩm. Khi người dùng chọn hồ sơ ở `/login`, React lưu `user_id` trong
`sessionStorage` và tự tải thêm hai hàng **Dành cho bạn** và **Lịch sử tương tác**.

```mermaid
sequenceDiagram
    participant UI as React
    participant API as Catalog API
    participant REC as Dịch vụ khuyến nghị
    participant DB as PostgreSQL
    UI->>API: GET /api/recommendations
    API->>REC: GET /v1/ranking
    REC->>REC: Tính điểm và xếp hạng ứng viên
    REC-->>API: Các parent_asin đã xếp hạng
    API->>API: Chọn mã theo trang
    API->>DB: Truy vấn theo parent_asin và vị trí
    DB-->>API: Tên, ảnh, giá và điểm đánh giá
    API-->>UI: items, strategy, reason, has_more
```

*Hình 1. Trình tự xử lý một yêu cầu khuyến nghị.* [Tải ảnh PNG](docs/images/luong-khuyen-nghi.png)

**Thứ tự hiển thị.** Dịch vụ khuyến nghị nhận `user_id` và `model`, sau đó trả về danh sách mã sản phẩm `parent_asin` đã xếp hạng.
Catalog API cắt trang trước khi truy vấn PostgreSQL. Truy vấn dùng `WITH ORDINALITY` để đánh số
vị trí và `ORDER BY` để trả sản phẩm đúng thứ tự. Ví dụ, trang chủ lấy 8 sản phẩm đầu.
Khi mở **Xem thêm gợi ý**, trang đầu lấy các hạng 1–24 và trang tiếp theo lấy các hạng 25–48.
Điểm đánh giá và giá bán chỉ dùng để hiển thị.

**Đối chiếu lịch sử.** Danh sách hồ sơ đến từ bảng ánh xạ người dùng của LightGCN qua
`/api/auth/users`. API `/api/recommendations/history` lấy các tương tác trong tập huấn luyện
LightGCN và giữ thứ tự dòng của từng hồ sơ. Khi đổi mô hình, chỉ hàng gợi ý thay đổi.
Hàng lịch sử là mốc đối chiếu chung, không thể hiện ngày mua hay giá tại thời điểm mua.

### Huấn luyện và suy luận

Ba mô hình được huấn luyện ngoại tuyến trong các [notebook](ml/notebook/). Dịch vụ khuyến nghị
nạp cả ba mô hình một lần khi khởi động và tính lại thứ hạng theo hồ sơ mỗi khi nhận yêu cầu.
Tập kiểm định và tập kiểm thử chỉ dùng để đánh giá ngoại tuyến.

| Mô hình | Cách tính điểm | Sản phẩm đã tương tác |
| --- | --- | --- |
| LightGCN | Tính tích vô hướng giữa vector người dùng và từng vector sản phẩm. | Loại các sản phẩm đã có trong tập huấn luyện của hồ sơ. |
| SASRecText | Dùng cơ chế tự chú ý để mã hóa chuỗi tương tác, kết hợp biểu diễn văn bản BLaIR của sản phẩm. | Cấu hình hiện tại cho phép gợi ý lại (`exclude_history=False`). |
| GRU4Rec-style | Dùng mạng GRU để mã hóa tối đa 50 tương tác gần nhất trong dữ liệu huấn luyện và chấm điểm ứng viên. | Cho phép gợi ý lại. |

Vì mỗi mô hình xử lý lịch sử khác nhau, một sản phẩm từng tương tác có thể xuất hiện lại
khi chọn SASRecText hoặc GRU4Rec-style. Catalog API giữ nguyên kết quả của từng mô hình.

### Phạm vi mô phỏng

Chọn hồ sơ là thao tác mô phỏng đăng nhập. Mọi khách truy cập đều có thể chọn một hồ sơ
và xem lịch sử tương ứng. Giỏ hàng, danh sách yêu thích và đơn hàng mô phỏng được lưu theo
hồ sơ trong `localStorage` của trình duyệt. Các thao tác này không phát sinh thanh toán
hay cập nhật mô hình.

## Checkpoint và dữ liệu mô hình

LightGCN sử dụng trực tiếp các vector người dùng và sản phẩm đã học. SASRecText và GRU4Rec-style
nạp trọng số từ tệp checkpoint PyTorch (`.pt`). Với mỗi mô hình, cần dùng các tệp cùng phiên bản
để mã sản phẩm khớp với dữ liệu huấn luyện.

| Mô hình | Tệp cần cho suy luận | Liên kết |
| --- | --- | --- |
| LightGCN | `user_emb.npy`, `item_emb.npy`, `user_mapping.parquet`, `item_mapping.parquet`, `train_interactions.parquet` | [Bộ vector và dữ liệu][lightgcn] |
| SASRecText | `best.pt`, `histories.json` | [Checkpoint và lịch sử][sasrectext] |
| GRU4Rec-style | `best_model.pt`, `item_mapping.json`, `data_config.json`, `train.parquet` | [Checkpoint và dữ liệu][gru4rec] |

<!-- Thay đường dẫn bên dưới bằng liên kết chia sẻ bộ tệp của từng mô hình khi có. -->
[lightgcn]: https://drive.google.com/drive/folders/1EEPpiuomIcJ8EPoAeQEj3oK5avsh4-fw?usp=sharing
[sasrectext]: ml/artifacts/sasrectext/
[gru4rec]: ml/artifacts/gru4rec-style/

## Chạy dự án trên máy cá nhân

Bộ dữ liệu demo gồm 25.612 sản phẩm, trong đó có 85 sản phẩm bổ sung cho SASRecText.
Khi tạo cơ sở dữ liệu mới, [schema.sql](backend/schema.sql) chỉ tạo bảng và chỉ mục.
Dữ liệu PostgreSQL cần được khôi phục từ bản sao lưu riêng.

Hai cách chạy dưới đây đều dùng PostgreSQL trong Docker Desktop. Nếu chưa có `backend/.env`,
hãy sao chép `backend/.env.example` thành `backend/.env` và đặt `POSTGRES_PASSWORD`.

<details>
<summary>Chạy bằng Docker Desktop và Node.js</summary>

Chạy các lệnh sau trong PowerShell tại thư mục gốc.

```powershell
docker compose --env-file backend/.env up -d --build --wait
cd frontend
npm.cmd ci
npm.cmd run dev
```

Mở [giao diện](http://127.0.0.1:5173) hoặc [tài liệu API](http://127.0.0.1:8000/docs).

</details>

<details>
<summary>Chạy riêng hai dịch vụ FastAPI bằng Python</summary>

Tại thư mục gốc, cài các thư viện Python và khởi động PostgreSQL.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python -m pip install -e './backend[dev]' -e './services/recommendation[dev]'
docker compose --env-file backend/.env up -d --wait db
```

Dừng hai container `api` và `recommendation` nếu đang chạy để tránh trùng cổng.
Mở hai cửa sổ PowerShell tại thư mục gốc và chạy mỗi lệnh trong một cửa sổ.

```powershell
.\.venv\Scripts\python -m uvicorn recommender.main:app --port 8001
.\.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000
```

</details>

## Tài liệu thiết kế

- [Phân chia trách nhiệm giữa hai dịch vụ](docs/MICROSERVICES.md)
- [Luồng API theo chức năng](docs/LUONG_API.md)
- [Phân tích cơ sở dữ liệu](docs/PHAN_TICH_CO_SO_DU_LIEU.md)
- [Phân tích và thiết kế ban đầu](docs/PHAN_TICH_THIET_KE_HE_THONG.md) có một số luồng cũ để đối chiếu với kiến trúc hiện tại.
