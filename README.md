# Recommendation_System

## Các luồng chức năng đã triển khai

Website dùng React để hiển thị, FastAPI để cung cấp API, PostgreSQL để lưu
metadata sản phẩm và embeddings LightGCN để xếp hạng khuyến nghị. Các sơ đồ
Mermaid dưới đây mô tả hành vi hiện tại, có thể xem trực tiếp trên GitHub.

### 1. Vào trang chủ và tự tải khuyến nghị

Khi vào `/`, giao diện đọc cấu hình demo. Nếu demo được bật, giao diện khôi phục
user_id đã chọn từ `sessionStorage`; nếu không có hồ sơ hoặc demo bị tắt, người
dùng được xem là khách. Khuyến nghị tự tải, không cần bấm nút tạo gợi ý.

```mermaid
flowchart TD
    A["Mở trang chủ /"] --> B["Đọc cấu hình demo"]
    B --> C{"Demo bật và có user_id đã lưu?"}
    C -->|Có| D["Gọi API khuyến nghị với user_id"]
    C -->|Không| E["Gọi API khuyến nghị cho khách"]
    D --> F{"User có trong mô hình?"}
    F -->|Có| G["LightGCN: sản phẩm chưa tương tác"]
    F -->|Không| H["Phổ biến theo số lượt đánh giá"]
    E --> H
    G --> I["Hiển thị Dành cho bạn"]
    H --> J["Hiển thị Gợi ý khám phá"]
```

Khách mới và user_id chưa có trong mô hình nhận sản phẩm thuộc `Video Games`,
xếp theo `rating_number` giảm dần. Đây là cách xử lý cold-start bằng độ phổ biến,
không phải kết quả cá nhân hóa của LightGCN.

Banner nền trắng tải 8 sản phẩm phổ biến và tự chuyển mỗi 6 giây. Không có nút
chuyển/tạm dừng hiển thị; tự chuyển dừng khi rê chuột, focus bên trong banner,
ẩn tab hoặc bật tùy chọn giảm chuyển động. Các hàng sản phẩm bên dưới cuộn ngang.

### 2. Chọn, đổi người dùng và đăng xuất

Biểu tượng người dùng ở góc phải có trên mọi trang. Danh sách chỉ tải khi mở menu
và chế độ demo đang bật. API trả 50 ID mỗi trang; vùng danh sách cao tối đa 240px,
cuộn bên trong, có tìm kiếm theo ID và nút Trước/Sau.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Menu tài khoản
    participant API as FastAPI
    participant S as sessionStorage
    U->>UI: Bấm biểu tượng người dùng
    UI->>API: GET /api/recommendations/demo-users?q=&offset=0
    API-->>UI: Tối đa 50 ID, tổng số, trang tiếp theo
    U->>UI: Chọn một ID hoặc đổi sang ID khác
    UI->>S: Lưu user_id
    UI->>UI: Cập nhật hồ sơ dùng chung và đóng menu
    Note over UI,API: Nếu đang ở trang chủ, tải khuyến nghị ngay; trang khác tải khi về trang chủ
    U->>UI: Mở menu và chọn Đăng xuất
    UI->>S: Xóa user_id
    UI->>UI: Chuyển về khách, cập nhật khuyến nghị trên trang chủ
```

Tải lại trang trong cùng phiên vẫn giữ hồ sơ đã chọn. Đây là **chuyển hồ sơ demo**,
chưa phải đăng nhập bằng mật khẩu hay xác thực danh tính. Khi
`RECOMMENDATION_DEMO_ENABLED=false`, API từ chối liệt kê user và khuyến nghị bằng
user_id truyền vào; giao diện chỉ hiển thị trạng thái khách.

### 3. Xử lý khuyến nghị LightGCN ở backend

`GET /api/recommendations?user_id=...&limit=8` đi qua router, service rồi ghép
metadata trong PostgreSQL. Giới hạn `limit` từ 1 đến 50. Bộ artifacts được tải
một lần cho mỗi tiến trình khi cần dùng mô hình.

```mermaid
flowchart TD
    A["user_id hợp lệ trong chế độ demo"] --> B["Tra user_idx trong mapping"]
    B --> C["Lấy vector người dùng"]
    C --> D["Điểm = item_emb × user_emb"]
    D --> E["Loại item đã tương tác trong tập train"]
    E --> F["Xếp điểm giảm dần; hòa điểm theo item_idx"]
    F --> G["Ánh xạ item_idx sang parent_asin"]
    G --> H["JOIN metadata PostgreSQL theo thứ tự xếp hạng"]
    H --> I["Lấy tối đa K sản phẩm và trả về giao diện"]
```

Mapping dùng chỉ số tường minh, không dựa vào thứ tự dòng Parquet. Khi tải,
service kiểm tra kích thước vector, giá trị hữu hạn, tính duy nhất của mapping và
chỉ số train. Item thiếu metadata bị bỏ qua trước khi lấy K, để item tiếp theo
có thể lấp vị trí đó. Nếu hết ứng viên, kết quả có thể ít hơn K hoặc rỗng.
Validation/test không được đọc trong luồng phục vụ. Việc bấm xem sản phẩm hiện
chưa cập nhật lịch sử train hoặc embeddings.

### 4. Tìm kiếm, lọc và xem chi tiết sản phẩm

```mermaid
flowchart LR
    A["Tìm kiếm trên thanh đầu trang"] --> B["/explore?q=..."]
    B --> C["Chọn danh mục hoặc trang"]
    C --> D["GET /api/products"]
    D --> E["Hiển thị lưới sản phẩm"]
    E --> F["Chọn sản phẩm"]
    F --> G["GET /api/products/parent_asin"]
    G --> H["Chi tiết: ảnh, đánh giá, mô tả, thông số"]
    H -->|Về danh sách| B
```

Từ khóa, danh mục và số trang nằm trong URL; đổi bộ lọc đưa phân trang về trang
đầu. Danh mục lấy từ `/api/products/categories`. Khi mở chi tiết từ danh sách,
nút quay lại giữ bộ lọc và trang trước đó; mở từ trang chủ thì quay về trang chủ.
Chi tiết có thể mở trực tiếp bằng URL. Giá chỉ là giá ghi nhận trong nguồn,
không suy diễn tiền tệ hoặc giá bán hiện tại.

### 5. Trạng thái lỗi và tùy chọn giao diện

| Tình huống | Hành vi hiện tại |
| --- | --- |
| API đang xử lý | Hiển thị trạng thái tải; bỏ phản hồi cũ khi đổi truy vấn |
| Không có kết quả tìm kiếm | Hiển thị danh sách rỗng và cách bỏ bộ lọc |
| Sản phẩm không tồn tại | HTTP 404 và thông báo trên trang chi tiết |
| Ảnh thiếu hoặc tải lỗi | Hiển thị ô ảnh dự phòng |
| Khuyến nghị hoặc danh sách user lỗi | Thông báo lỗi và nút thử lại riêng |
| Artifacts thiếu hoặc không tương thích | HTTP 503 cho suy luận; khách vẫn có thể dùng xếp hạng phổ biến nếu database hoạt động |
| PostgreSQL lỗi | HTTP 503, không trả chi tiết kết nối cho trình duyệt |
| Chọn sáng/tối | Đổi giao diện và lưu lựa chọn vào `localStorage` |

Phạm vi hiện tại chưa có checkout, đăng nhập xác thực, ghi nhận tương tác mới,
huấn luyện lại hoặc Redis. File `backend/import_products.py` hiện thiếu trong
workspace; phần hướng dẫn import bên dưới mô tả công cụ trước đó và chỉ chạy
được sau khi file này được khôi phục. Kiểm thử import tương ứng cũng đang bị chặn.

## Giao diện React

`frontend/` sử dụng React, TypeScript, Vite, Tailwind CSS và React Router. Giao
diện lấy dữ liệu thật từ API. Bộ lọc và phân trang được lưu trong URL; trang chi
tiết có thể mở trực tiếp. Lựa chọn sáng/tối được lưu trong `localStorage`.

Trang chủ `/` có bố cục lấy cảm hứng từ Microsoft Store: banner nền trắng và các
hàng sản phẩm cuộn ngang. `/explore` hiển thị danh sách đầy đủ, lọc theo danh mục
và phân trang. Thanh tìm kiếm dùng chung trên mọi trang. Liên kết cũ `/?q=...`
chuyển sang `/explore` và giữ nguyên tham số lọc.

Trên điện thoại, thanh điều hướng bên trái chuyển thành hàng ngang. Trang chủ
và trang khám phá dùng chung `ProductCard.tsx`. Khuyến nghị tự tải khi vào trang
chủ. Banner luân phiên tối đa 8 sản phẩm phổ biến thuộc `Video Games`, mỗi 6
giây; dừng khi rê chuột, thao tác bàn phím bên trong, ẩn tab hoặc bật giảm chuyển
động. Các nút chuyển và tạm dừng không hiển thị.

### Khuyến nghị và chế độ demo người dùng

Cài thư viện trong `backend/requirements.txt`, gồm NumPy và PyArrow, rồi khởi
động lại API. `GET /api/recommendations?limit=8` trả sản phẩm `Video Games` xếp
theo số lượt đánh giá cho khách. Phản hồi có `items`, `strategy` (`popular` hoặc
`lightgcn`) và `reason` (`guest`, `unknown_user` hoặc `known_user`). `limit` nhận
giá trị từ 1 đến 50.

Để demo trên máy, đặt `RECOMMENDATION_DEMO_ENABLED=true` trong `.env` và khởi
động lại API. Bấm biểu tượng người dùng ở góc phải, chọn một ID từ danh sách,
ví dụ `AEVPPTMG43C6GWSR7I2UGRQN7WFQ`. Danh sách có 50 ID mỗi trang, tìm kiếm theo
ID và nút Trước/Sau; vùng cuộn cao tối đa 240px.

`GET /api/recommendations/demo-users?q=...&offset=0` chỉ trả danh sách khi demo
được bật. Hồ sơ đã chọn được lưu trong `sessionStorage` và tự dùng lại khi về
trang chủ. Chọn dòng khác để đổi người dùng; chọn **Đăng xuất** để trở về khách.
Không cần bấm nút tạo khuyến nghị. `GET /api/recommendations/demo-settings` cho
giao diện biết chế độ demo có được bật hay không.

Khi demo được bật, `/api/recommendations?user_id=...&limit=8` tính tích vô hướng
giữa vector người dùng và các vector sản phẩm, loại tương tác trong tập train,
rồi ghép ASIN đã xếp hạng với metadata PostgreSQL trước khi lấy đủ số lượng.
ID chưa biết dùng xếp hạng phổ biến; hết ứng viên trả danh sách rỗng. Bộ tệp mô
hình thiếu hoặc không tương thích trả HTTP 503 cho suy luận, nhưng xếp hạng cho
khách vẫn hoạt động nếu cơ sở dữ liệu sẵn sàng. Hòa điểm được xử lý theo thứ tự
`item_idx`; sản phẩm thiếu metadata bị bỏ qua.

Bộ tệp mặc định nằm ở `ml/artifacts/lightgcn/`; có thể đổi đường dẫn bằng
`RECOMMENDATION_ARTIFACTS`. Chỉ số ánh xạ tường minh xác định hàng tương ứng trong
embeddings. Luồng phục vụ không đọc tập validation/test. Mỗi tiến trình tải bộ
tệp một lần; cần khởi động lại API sau khi thay toàn bộ bộ tệp tương thích.
Hệ thống chưa huấn luyện lại hoặc cập nhật vector khi người dùng bấm sản phẩm.

Khi triển khai công khai, giữ `RECOMMENDATION_DEMO_ENABLED=false`: ID trong bộ
dữ liệu không phải bằng chứng xác thực. Cá nhân hóa trong môi trường production
cần xác định danh tính từ phiên đã xác thực và ánh xạ sang người dùng mô hình.
Hiện chưa có đăng nhập xác thực hoặc Redis. Cần kiểm thử tải cho bước xếp hạng
toàn bộ ứng viên và ghép metadata trước khi mở rộng.

### Chạy và kiểm tra giao diện

Khởi động PostgreSQL và API theo hướng dẫn bên dưới, rồi mở terminal thứ hai:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Mở http://127.0.0.1:5173. Vite chuyển tiếp yêu cầu `/api` tới
`http://127.0.0.1:8000`. Khi backend lỗi, giao diện hiển thị trạng thái thử lại.
Danh mục được lấy từ `GET /api/products/categories`.

```powershell
npm.cmd run build
npm.cmd test
```

Khi API, cơ sở dữ liệu và Vite đang chạy, thực hiện `node scripts/smoke.mjs`
trong `frontend/` để kiểm tra tìm kiếm, điều hướng chi tiết, chọn hồ sơ khuyến
nghị và bố cục điện thoại với dữ liệu thật. Ảnh kiểm tra được lưu ở
`frontend/test-results/live/`, thư mục này được Git bỏ qua.

Lệnh build kiểm tra kiểu TypeScript và xuất kết quả vào `frontend/dist/`.
Kiểm thử trình duyệt dùng Playwright với Google Chrome đã cài và phản hồi API
giả lập dành riêng cho kiểm thử. Khi triển khai, phục vụ `dist/` bằng máy chủ
tệp tĩnh, chuyển `/api` tới FastAPI và trả `index.html` cho các đường dẫn React
như `/products/{asin}`. Proxy phát triển của Vite không nằm trong bản build;
`vite preview` không phải máy chủ production. Backend và cơ sở dữ liệu cần
được triển khai riêng.

Mã giao diện sản phẩm nằm trong `src/products/`: kiểu dữ liệu API, danh sách,
chi tiết, ảnh và khuyến nghị. `App.tsx` quản lý định tuyến và khung trang;
`DemoProfile.tsx` quản lý hồ sơ demo dùng chung và menu chọn người dùng.
`useResource.ts` hủy yêu cầu khi đường dẫn hoặc bộ lọc thay đổi. `styles.css`
chứa các biến giao diện và định dạng dùng chung; Tailwind hỗ trợ bố cục.
Kiểm thử nằm ở `frontend/tests/`.

Dữ liệu nguồn chưa xác định chắc chắn tiền tệ hoặc giá hiện tại. Thẻ sản phẩm
không đại diện cho một đề nghị bán hàng; trang chi tiết ghi rõ giới hạn của giá
nguồn. Hiện chưa có thanh toán, xác thực hoặc bộ lọc theo nền tảng chơi game.

## Danh mục sản phẩm

PostgreSQL lưu metadata sản phẩm. Embeddings và ánh xạ mô hình nằm trong
`ml/artifacts/lightgcn/`. Danh mục giữ `rating_number` và không lưu videos.

### Thiết lập trên máy với PowerShell

Khởi động Docker Desktop, sau đó chạy từ thư mục gốc dự án:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
# Đặt POSTGRES_PASSWORD ngẫu nhiên trong .env trước khi chạy PostgreSQL.
docker compose up -d --wait db
```

### Nhập dữ liệu sản phẩm

**Trạng thái hiện tại:** workspace thiếu `backend/import_products.py`. Các lệnh
và hành vi dưới đây mô tả công cụ trước đó, cần khôi phục file trước khi sử dụng.

Docker Compose đọc `.env`. Công cụ nhập dữ liệu dùng biến môi trường PostgreSQL
hoặc `DATABASE_URL`, không tự đọc `.env`:

```powershell
$env:PGHOST = '127.0.0.1'
$env:PGPORT = '5432'
$env:PGDATABASE = 'recommendation'
$env:PGUSER = 'recommendation'
$env:PGPASSWORD = Read-Host 'Mật khẩu PostgreSQL'
.\.venv\Scripts\python -m backend.import_products --dry-run
.\.venv\Scripts\python -m backend.import_products
Remove-Item Env:PGPASSWORD
```

Đầu vào mặc định là `ml/metadata/meta_Video_Games.jsonl`; dùng `--path` để đổi.
Công cụ tạo bảng từ `backend/schema.sql`, xử lý từng lô 1.000 dòng trong một
giao dịch. Bản ghi không hợp lệ làm hoàn tác toàn bộ lần nhập. Chạy lại cập nhật
các sản phẩm trùng `parent_asin`, không tạo bản sao và không xóa sản phẩm vắng
mặt trong nguồn. `CREATE TABLE IF NOT EXISTS` chỉ khởi tạo bảng, không quản lý
các lần thay đổi cấu trúc bảng.

Giá dạng số được giữ nguyên. Giá thiếu, âm, không hữu hạn hoặc không phân tích
được, như `from 29.99`, trở thành SQL NULL và được đếm trong báo cáo cuối.
Tiêu đề rỗng được giữ từ nguồn; giao diện dùng ID thay thế. JSONB lưu URL ảnh và
các thuộc tính sản phẩm thay đổi theo bản ghi. File JSONL nguồn không bị sửa.
Danh mục nhập cả sản phẩm ngoài ánh xạ mô hình; khi khuyến nghị, sản phẩm được
ánh xạ nhưng thiếu metadata sẽ bị bỏ qua.

### Kiểm tra dữ liệu và backend

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
# Đặt TEST_DATABASE_URL để chạy các kiểm thử tích hợp PostgreSQL.
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM products;"'
```

Kiểm thử tích hợp dùng bảng tạm để kiểm tra hành vi với PostgreSQL. Không đặt
`TEST_DATABASE_URL` thì các ca cần cơ sở dữ liệu sẽ bị bỏ qua. Bộ kiểm thử import
hiện không chạy được do thiếu file công cụ đã nêu ở trên.

Cổng cơ sở dữ liệu chỉ mở trên localhost. Volume có tên giữ dữ liệu qua
`docker compose down`; `docker compose down -v` xóa dữ liệu trong volume.
Khi triển khai production, cần cấu hình sao lưu, cấp thông tin bí mật an toàn
và tài khoản cơ sở dữ liệu với quyền phù hợp cho ứng dụng.

## API sản phẩm

### Tổ chức mã nguồn

`backend/app/main.py` tạo ứng dụng, gắn router, cấu hình CORS và xử lý lỗi chung.
`config.py` đọc biến môi trường; `database.py` quản lý kết nối PostgreSQL theo
từng yêu cầu. Psycopg kiểm tra cấu hình khi kết nối.

Mã sản phẩm nằm trong `backend/app/products/`:

- `router.py`: tham số HTTP, mã trạng thái và lắp ráp phản hồi.
- `schemas.py`: cấu trúc phản hồi và cách trình bày ảnh, tiêu đề.
- `repository.py`: SQL có tham số, trả bản ghi và số lượng, không xử lý HTTP.

Luồng xử lý là router → repository → PostgreSQL → cấu trúc phản hồi.
`tests/products/test_api.py` kiểm tra hợp đồng HTTP và hành vi cơ sở dữ liệu.
Chỉ thêm kiểm thử repository riêng cho truy vấn chưa được kiểm tra ở đây.
`backend/app/recommendations/` chứa router, cấu trúc phản hồi và dịch vụ suy luận
LightGCN; dịch vụ ghép các item đã xếp hạng với metadata sản phẩm.

### Chạy API trên máy

Sau khi PostgreSQL đã chạy và có dữ liệu sản phẩm, thực hiện từ thư mục gốc:

```powershell
.\.venv\Scripts\python -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python -m uvicorn backend.app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Mở http://127.0.0.1:8000/docs để xem và thử API. Uvicorn đọc `.env`; API nhận các
biến `POSTGRES_*`, có thể ghi đè bằng `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`,
`PGPASSWORD`. Nếu đặt `DATABASE_URL`, giá trị này được ưu tiên. Máy chủ cơ sở dữ
liệu mặc định là `127.0.0.1`.

| API | Chức năng |
| --- | --- |
| `GET /api/products?page=1&page_size=24` | Danh sách thẻ sản phẩm, tổng số sản phẩm và số trang |
| `GET /api/products?q=mario&category=Video%20Games` | Tìm một phần tiêu đề, không phân biệt hoa/thường; lọc chính xác danh mục |
| `GET /api/products/categories` | Danh sách tên danh mục có trong cơ sở dữ liệu |
| `GET /api/products/{parent_asin}` | Metadata đầy đủ của sản phẩm; trả 404 nếu không tồn tại |

Trang bắt đầu từ 1; kích thước trang từ 1 đến 100, mặc định 24. Kết quả sắp theo
số lượt đánh giá giảm dần, sau đó theo `parent_asin` tăng dần để giữ thứ tự ổn
định khi hòa. Trang vượt phạm vi trả `items` rỗng nhưng giữ `total`. Tham số
không hợp lệ trả HTTP 422; lỗi cơ sở dữ liệu trả HTTP 503 và ẩn thông tin kết nối.

Thẻ sản phẩm có `parent_asin`, `title`, `store`, `main_category`, `average_rating`,
`rating_number`, `price`, `image_url`. Chi tiết bổ sung `categories`, `features`,
`description`, `images`, `details`. Giá trả dưới dạng **chuỗi thập phân hoặc null**;
điểm đánh giá là số JSON. Không suy diễn tiền tệ từ nguồn. Ảnh ưu tiên biến thể
MAIN, sau đó lần lượt chọn `hi_res`, `large`, `thumb`; có thể trả null. Tiêu đề
thiếu được thay bằng ID sản phẩm; ảnh lỗi có ô dự phòng. Các API này phục vụ duyệt
danh mục; khuyến nghị nằm ở nhóm `/api/recommendations`.

Trong môi trường Vite, CORS cho phép `http://localhost:5173` và
`http://127.0.0.1:5173`. Đặt `CORS_ORIGINS`, phân cách bằng dấu phẩy, để cho phép
nguồn giao diện khác. API hiện mở một kết nối cho mỗi yêu cầu, tìm kiếm bằng cách
quét tiêu đề. Cần đo tải trước khi thêm pool kết nối hoặc chỉ mục tìm kiếm.

Kiểm thử API chạy bằng lệnh unittest ở trên. Cài thư viện phát triển trước;
đặt `TEST_DATABASE_URL` để chạy các ca dùng bảng tạm trong PostgreSQL.
