# Hệ thống khuyến nghị sản phẩm

Website giúp người dùng khám phá trò chơi và phụ kiện trong bộ dữ liệu Amazon Video Games.
Với cùng một hồ sơ, người dùng có thể so sánh gợi ý của **LightGCN, SASRecText và GRU4Rec-style**
với các sản phẩm đã tương tác trong tập huấn luyện.

## Kiến trúc hệ thống

Hệ thống tách phần phục vụ website và phần suy luận thành **hai dịch vụ FastAPI** giao tiếp qua HTTP.
Catalog API đảm nhiệm vai trò *Backend for Frontend* (BFF), tức là tổng hợp dữ liệu theo nhu cầu của giao diện.
Recommendation Service chịu trách nhiệm tính điểm và xếp hạng sản phẩm.
Cách phân chia này cho phép thay đổi mô hình mà vẫn giữ nguyên API và cách hiển thị sản phẩm.

### Sơ đồ triển khai

Docker Compose chạy bốn container trên cùng một máy. Trình duyệt tải ứng dụng React từ Nginx
và gửi yêu cầu đến cùng địa chỉ qua đường dẫn `/api/`. Trong cấu hình production, chỉ Nginx
mở cổng `127.0.0.1:8080` trên máy chủ. Khi chia sẻ demo, Cloudflare Tunnel có thể chuyển tiếp
lưu lượng từ một địa chỉ HTTPS công khai đến cổng này.

```mermaid
flowchart TB
    UI["Trình duyệt · React và TypeScript"]
    subgraph Docker["Docker Compose"]
        WEB["Nginx · 8080"]
        API["Catalog API · 8000"]
        REC["Dịch vụ khuyến nghị · 8001"]
        DB[("PostgreSQL · 5432")]
        WEB -->|Chuyển tiếp /api/| API
        API -->|Truy vấn SQL| DB
        API -->|HTTP nội bộ| REC
    end
    UI -->|Tải giao diện và gọi API| WEB
    FILES["Tệp mô hình trong ml/artifacts"] -->|Gắn chỉ đọc| REC
```

*Hình 1. Các thành phần của hệ thống khi triển khai bằng Docker Compose.* [Tải ảnh PNG](docs/images/kien-truc-he-thong.png)

| Thành phần | Trách nhiệm | Mã nguồn |
| --- | --- | --- |
| Giao diện và Nginx | Hiển thị danh mục, hồ sơ, gợi ý và lịch sử. Nginx phục vụ bản build React và chuyển tiếp yêu cầu API. | [frontend](frontend/) |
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

*Hình 2. Trình tự xử lý một yêu cầu khuyến nghị. Sơ đồ lược bỏ bước chuyển tiếp của Nginx.* [Tải ảnh PNG](docs/images/luong-khuyen-nghi.png)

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

Các [notebook](ml/notebook/) huấn luyện mô hình ngoại tuyến. Khi khởi động, dịch vụ khuyến nghị
nạp các [tệp đã huấn luyện](ml/artifacts/) một lần vào bộ nhớ của tiến trình. Mỗi yêu cầu
tính lại thứ hạng cho hồ sơ và mô hình được chọn. Các tập validation và test dành cho đánh giá ngoại tuyến.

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

## Chạy thử bản production trên máy

Để gửi link cho người khác, xem [Chia sẻ demo tạm thời hoặc triển khai lên VPS](docs/DUA_DEMO_LEN_VPS.md).

Dùng Docker Compose hỗ trợ `!reset` và `!override`. Chuẩn bị `backend/.env` theo
`backend/.env.example` và giữ 11 tệp mô hình được liệt kê trong `compose.prod.yaml`.
Hai chế độ dùng chung volume PostgreSQL nên chỉ chạy một chế độ tại một thời điểm.
Nếu dùng volume mới, khởi động riêng `db` và khôi phục dữ liệu trước. API chỉ sẵn sàng khi có sản phẩm.

Từ thư mục gốc, chạy trong PowerShell

```powershell
$prod = @('--env-file', 'backend/.env', '-f', 'compose.yaml', '-f', 'compose.prod.yaml')
docker compose @prod up -d --build --wait
docker compose @prod ps
```

Mở [trang demo](http://127.0.0.1:8080) và chọn hồ sơ ở [trang đăng nhập](http://127.0.0.1:8080/login).
Nginx phục vụ React và chuyển tiếp `/api/`. Chỉ cổng 8080 trên máy cục bộ được mở.
Cả ba mô hình phải nạp xong trước khi giao diện khởi động.

Để quay lại Vite, chạy `docker compose @prod down` trong cùng cửa sổ rồi làm theo phần bên dưới.
Giữ nguyên volume dữ liệu bằng cách tránh tùy chọn `-v`.

Khi đưa lên VPS, cấu hình tên miền và HTTPS ở proxy phía trước cổng 8080.
Nginx đang giới hạn API ở 20 yêu cầu/giây theo IP, cho phép thêm 40 yêu cầu tức thời.
Nếu proxy che IP khách, hãy chuyển giới hạn ra proxy ngoài để tránh dùng chung hạn mức.

## Chạy khi phát triển

Cần có Python, Node.js và Docker Desktop. Chạy các lệnh sau bằng PowerShell
tại thư mục gốc dự án.

**1. Khởi động các service**

Nếu chưa có `backend/.env`, sao chép `backend/.env.example` và đặt `POSTGRES_PASSWORD`.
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

Docker chạy [schema.sql](backend/schema.sql) khi tạo volume mới. Tệp này chỉ tạo bảng và chỉ mục.
Bản sao từ Git chưa có dữ liệu PostgreSQL và công cụ nhập dữ liệu gốc. Hãy khôi phục bản sao lưu
theo [hướng dẫn chuyển dữ liệu](docs/DUA_DEMO_LEN_VPS.md). Bộ dữ liệu demo gồm 25.612 sản phẩm,
trong đó có 85 sản phẩm bổ sung để phủ đủ danh sách ứng viên của SASRecText.

## Chạy Python cục bộ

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

Đặt `TEST_DATABASE_URL` để chạy kiểm thử tích hợp PostgreSQL. Các kiểm thử này dùng bảng tạm.
Playwright dùng Chrome và API giả lập. Khi kiểm tra tích hợp trên bản chạy thật, chọn cùng một hồ sơ,
đổi lần lượt ba mô hình và đối chiếu thứ tự sản phẩm giữa trang chủ và trang gợi ý.

## Tài liệu thiết kế

- [Ranh giới dịch vụ và vận hành](docs/MICROSERVICES.md)
- [Luồng API theo chức năng](docs/LUONG_API.md)
- [Phân tích cơ sở dữ liệu](docs/PHAN_TICH_CO_SO_DU_LIEU.md)
- [Phân tích và thiết kế ban đầu](docs/PHAN_TICH_THIET_KE_HE_THONG.md) có một số luồng cũ để đối chiếu với kiến trúc hiện tại.
