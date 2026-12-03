# Hệ thống khuyến nghị sản phẩm

Website demo khám phá game và phụ kiện từ dữ liệu Amazon, sử dụng **LightGCN**
để gợi ý sản phẩm cho từng người dùng.

## Chức năng chính

- Tìm kiếm sản phẩm, lọc danh mục và xem chi tiết.
- Tự hiển thị khuyến nghị khi vào trang chủ.
- “Xem thêm gợi ý” mở trang Dành cho bạn, mỗi trang 24 sản phẩm; xem chi tiết rồi quay lại vẫn giữ trang đang xem.
- Chọn người dùng qua biểu tượng tài khoản ở góc phải; danh sách có cuộn và phân trang.
- Đổi hồ sơ demo qua menu tài khoản.
- Giao diện sáng/tối, hỗ trợ điện thoại.

Trang chủ hiển thị mỗi danh mục chính có sản phẩm thành một hàng, theo thứ tự cố định. Các vùng xếp hạng độc lập nên một sản phẩm có thể xuất hiện ở nhiều vùng.
Chọn hồ sơ demo qua biểu tượng tài khoản để xem hàng Dành cho bạn và các hàng danh mục.
Chưa chọn hồ sơ: gọi API `/api/products` theo từng danh mục để duyệt sản phẩm.
Đã chọn hồ sơ: gọi API khuyến nghị theo model; có thể đổi sang hồ sơ khác.
Tạm thời chưa khuyến nghị cho hồ sơ ngoài mô hình.
Mỗi hàng giữ thứ tự LightGCN, không lọc rating hay thêm sản phẩm phổ biến.
Model, metadata và API liên kết sản phẩm bằng `parent_asin`, không dùng `asin` của biến thể.
Sản phẩm thiếu metadata hoặc đã tương tác trong train được bỏ qua.
“Xem tất cả” mở danh mục để duyệt sản phẩm.

API `/api/recommendations/home` trả các hàng trong một lần gọi.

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
train. Đây là hồ sơ demo từ dữ liệu Amazon, chưa phải đăng nhập bằng tài khoản.

## Công nghệ và thư mục

| Thành phần | Công nghệ | Thư mục |
| --- | --- | --- |
| Giao diện | React, TypeScript, Vite, Tailwind CSS | `frontend/` |
| API | FastAPI | `backend/app/` |
| Dữ liệu sản phẩm | PostgreSQL | Cấu hình trong `compose.yaml` |
| Mô hình khuyến nghị | LightGCN, NumPy | `ml/artifacts/lightgcn/` |

Backend: `app/core/` chứa settings, pool và lỗi chung; `products/` quản lý catalog;
`recommendations/` phục vụ LightGCN; `home/` chia riêng router, schema, SQL,
điều phối và logic chọn hàng. Kiểm thử nằm trong `backend/tests/`, dependency trong
`backend/pyproject.toml`, cấu hình riêng của máy trong `backend/.env`.

## Chạy trên máy

Cần có Python, Node.js và Docker Desktop. Chạy các lệnh sau bằng PowerShell
tại thư mục gốc dự án.

**1. Cài backend và khởi động cơ sở dữ liệu**

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e './backend[dev]'
# Chỉ sao chép nếu chưa có file backend/.env.
Copy-Item backend/.env.example backend/.env
```

Trong `backend/.env`, đặt `POSTGRES_PASSWORD` và đổi `RECOMMENDATION_DEMO_ENABLED=true`
để sử dụng danh sách chọn người dùng. Mở Docker Desktop, rồi chạy:

```powershell
docker compose --env-file backend/.env up -d --wait db
.\.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000
```

**2. Mở terminal khác để chạy giao diện**

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Truy cập **http://127.0.0.1:5173**. Tài liệu API: http://127.0.0.1:8000/docs.

Docker tự chạy `backend/schema.sql` khi khởi tạo volume PostgreSQL mới.
Schema tạo ba bảng `products`, `users`, `reviews`, cùng khóa ngoại và index.
Hai bảng `users`, `reviews` đã được tạo trên database hiện tại nhưng chưa nhập dữ liệu.
Volume đã có dữ liệu không tự chạy lại script khởi tạo. Đổi quy tắc phân nhóm cần
cập nhật biểu thức cột trong database hiện có. Đổi `.env` cần khởi động lại API.

**Dữ liệu cần có:** PostgreSQL phải có bảng `products` và dữ liệu sản phẩm.
Metadata lớn không được lưu trên Git. Hiện thiếu `backend/import_products.py`,
nên bản clone mới chưa có công cụ nhập dữ liệu; cần khôi phục công cụ này hoặc
khôi phục cơ sở dữ liệu đã có. Giữ đầy đủ bộ tệp mô hình trong `ml/artifacts/lightgcn/`.

## Kiểm tra

Trong `frontend/`:

```powershell
npm.cmd run build
npm.cmd test
```

Tại thư mục gốc:

```powershell
.\.venv\Scripts\python -m pytest backend/tests
```

Kiểm thử PostgreSQL cần `TEST_DATABASE_URL`; dữ liệu thử nằm trong bảng tạm.
Kiểm thử import được đánh dấu bỏ qua vì hiện thiếu công cụ nhập dữ liệu.

## Phạm vi demo

Chưa có thanh toán, đăng nhập xác thực hoặc cập nhật mô hình theo lượt xem mới.
Khi đưa website lên môi trường công khai, tắt `RECOMMENDATION_DEMO_ENABLED`.

## Tài liệu thiết kế

[Xem phân tích và thiết kế hệ thống](docs/PHAN_TICH_THIET_KE_HE_THONG.md): nghiệp vụ, kiến trúc, dữ liệu, API, sơ đồ luồng và các phần chưa hoàn thiện.

[Sơ đồ luồng API](docs/LUONG_API.md): thời điểm gọi và vai trò của từng endpoint.

[Phân tích cơ sở dữ liệu](docs/PHAN_TICH_CO_SO_DU_LIEU.md): thiết kế products, users, reviews và trạng thái nhập dữ liệu.
