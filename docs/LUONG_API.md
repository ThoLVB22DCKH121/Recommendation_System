# Luồng API và ranh giới nghiệp vụ

## Products — duyệt catalog

- `GET /api/products`: tìm kiếm, lọc danh mục và phân trang catalog.
- `GET /api/products/{parent_asin}`: chi tiết sản phẩm.
- `GET /api/products/{parent_asin}/reviews?page=1&page_size=5&rating=5`: review từ bảng `reviews`, nối bằng `parent_asin`; `rating` tùy chọn. Sắp xếp `reviewed_at DESC, review_id DESC`. Không có review khớp trả danh sách rỗng.

Không gọi mô hình. Thứ tự catalog hiện tại là `parent_asin`.

Catalog demo chỉ giữ sản phẩm xuất hiện trong `train_interactions.parquet`: nối `item_idx` với `item_mapping.parquet` để lấy `parent_asin`. Lần lọc database ngày 09/12/2026 giữ 25.527 sản phẩm; review của sản phẩm bị loại cũng được xóa, users và artifact mô hình giữ nguyên. Đây là thao tác dữ liệu một lần, không phải bộ lọc chạy trong API; khi nhập lại dữ liệu cần giữ cùng phạm vi train.

## Recommendations — kết quả cá nhân hóa

`GET /api/recommendations?user_id=...&page=1&limit=24` gọi service mô hình để lấy danh sách `parent_asin`, cắt trang rồi ghép metadata từ PostgreSQL.

`user_id` là bắt buộc: thiếu ID trả `422`, ID không có trong model trả `404`. Hồ sơ hợp lệ hết kết quả vẫn trả `200` với `items: []`. Sản phẩm trả trường `images` gốc.

Backend và frontend giữ nguyên item và thứ tự service mô hình trả về: không lọc nhóm, rating, ảnh; không loại trùng, thêm item hay xếp hạng lại. Service mô hình vẫn giữ quy tắc loại tương tác train hiện có trước khi trả kết quả.

## Home — trình bày trang chủ

Frontend gọi `GET /api/recommendations?user_id=...&limit=8&page=1` và hiển thị trực tiếp `items` thành hàng Dành cho bạn. Không còn module home ở backend.

Frontend luôn gọi products để hiển thị các hàng catalog. Đã chọn user: gọi thêm recommendations để hiển thị Dành cho bạn phía trên. Lỗi tải khuyến nghị không làm mất các hàng catalog. Bấm Xem thêm gợi ý mở recommendations, giữ cùng thứ tự model.

```mermaid
flowchart TD
    UI[Trang chủ] --> P[GET /api/products theo nhóm catalog]
    UI --> Q{Có hồ sơ?}
    Q -->|Có| L[GET /api/recommendations]
    L --> R[recommend: phân trang]
    R --> M[Service mô hình]
    M --> IDs[Danh sách parent_asin theo model]
    IDs --> Page[Cắt trang và ghép metadata]
    Page --> DB[(PostgreSQL)]
```

## Auth — hồ sơ demo

- `GET /api/auth/settings`: bật/tắt chế độ demo.
- `GET /api/auth/users?offset=...`: danh sách user thuộc mapping mô hình.
- Trang `/login` lưu user được chọn vào sessionStorage rồi về trang chủ.
- Đăng xuất xóa user khỏi sessionStorage rồi về `/login`; chưa có mật khẩu/JWT.

## Service mô hình nội bộ

`/health` kiểm tra sẵn sàng, `/v1/ranking` trả thứ tự ID và `/v1/users` trả danh sách hồ sơ. Frontend chỉ gọi backend, không gọi trực tiếp service mô hình.
