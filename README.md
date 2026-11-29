# Hệ thống khuyến nghị sản phẩm

Website demo khám phá game và phụ kiện từ dữ liệu Amazon, sử dụng **LightGCN**
để gợi ý sản phẩm cho từng người dùng.

## Chức năng chính

- Tìm kiếm sản phẩm, lọc danh mục và xem chi tiết.
- Tự hiển thị khuyến nghị khi vào trang chủ.
- “Xem thêm gợi ý” mở trang Dành cho bạn, mỗi trang 24 sản phẩm; xem chi tiết rồi quay lại vẫn giữ trang đang xem.
- Chọn người dùng qua biểu tượng tài khoản ở góc phải; danh sách có tìm kiếm và cuộn.
- Đổi người dùng hoặc đăng xuất để xem như khách mới.
- Giao diện sáng/tối, hỗ trợ điện thoại và banner sản phẩm tự chuyển.

Trang chủ có banner top game và tối đa 5 hàng sản phẩm. Các vùng xếp hạng độc lập nên một sản phẩm có thể xuất hiện ở nhiều vùng.
Khách mới xem các nhóm game và phụ kiện; hồ sơ có lịch sử được ưu tiên nhóm đã
tương tác trong tập train, kèm hàng Dành cho bạn. “Xem tất cả” mở đúng nhóm.
Hiệu ứng tương tác nhẹ tự tắt khi bật tùy chọn giảm chuyển động.

Sản phẩm giới thiệu cần từ 4 sao, 20 đánh giá và có URL ảnh. Phân nhóm dựa trên
`categories`, loại các nhãn mâu thuẫn rõ như sách/phim; metadata gốc không bị sửa.
Xếp hạng cho khách dùng điểm `(rating × lượt đánh giá + 400) / (lượt đánh giá + 100)`;
với hồ sơ đã biết, ưu tiên thứ tự LightGCN cho các sản phẩm có trong mô hình.
API `/api/recommendations/home` trả cả banner và các hàng trong một lần gọi.

## Luồng sử dụng

```mermaid
flowchart TD
    A["Vào trang chủ"] --> B{"Đã chọn người dùng?"}
    B -->|Chưa| C["Xem sản phẩm phổ biến"]
    B -->|Rồi| D["LightGCN gợi ý theo lịch sử"]
    C --> E["Chọn sản phẩm để xem chi tiết"]
    D --> E
    F["Đổi người dùng"] --> D
    G["Đăng xuất"] --> C
```

Khách mới xem sản phẩm được đánh giá nhiều. Khi chọn người dùng, hệ thống lấy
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
.\.venv\Scripts\python -m backend.migrate_catalog
.\.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000
```

**2. Mở terminal khác để chạy giao diện**

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Truy cập **http://127.0.0.1:5173**. Tài liệu API: http://127.0.0.1:8000/docs.

Chạy `backend.migrate_catalog` trước API khi nâng cấp database cũ. Lệnh thêm cột
nhóm/điểm/chất lượng tự tính và index, chạy lại được; không sửa metadata gốc.
PostgreSQL tự cập nhật các cột này khi sản phẩm thay đổi. Nếu sửa quy tắc phân nhóm,
cần migration mới để cập nhật biểu thức cột. Đổi `.env` cần khởi động lại API.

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
