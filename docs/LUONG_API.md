# Luồng API và ranh giới nghiệp vụ

## Products — duyệt catalog

- `GET /api/products`: tìm kiếm, lọc danh mục và phân trang catalog.
- `GET /api/products/{parent_asin}`: chi tiết sản phẩm.
- `GET /api/products/{parent_asin}/reviews?page=1&page_size=5&rating=5`: review từ bảng `reviews`, nối bằng `parent_asin`; `rating` tùy chọn. Sắp xếp `reviewed_at DESC, review_id DESC`. Không có review khớp trả danh sách rỗng.

Không gọi mô hình. Thứ tự catalog hiện tại là `parent_asin`.

Catalog ban đầu giữ 25.527 sản phẩm train LightGCN. Khi tích hợp SASRecText, bổ sung 85 metadata từ bản sao lưu local để phủ đầy đủ hai mô hình: tổng 25.612 sản phẩm. Không khôi phục review đã xóa của 85 sản phẩm này. Users và artifacts giữ nguyên; không lọc kết quả mô hình vì thiếu metadata. Khi nhập dữ liệu mới cần phủ hợp các `parent_asin` của ba mô hình. GRU4Rec-style dùng cùng 25.527 sản phẩm với LightGCN, không cần bổ sung metadata.

## Recommendations — kết quả cá nhân hóa

`GET /api/recommendations?user_id=...&model=sasrectext&page=1&limit=24` gọi service mô hình để lấy danh sách `parent_asin`, cắt trang rồi ghép metadata từ PostgreSQL.

`model` nhận `lightgcn` (mặc định), `sasrectext` hoặc `gru4rec`; giá trị khác trả `422`. Response `strategy` là tên mô hình đã chọn.

`user_id` là bắt buộc: thiếu ID trả `422`, ID không có trong model trả `404`. Hồ sơ hợp lệ hết kết quả vẫn trả `200` với `items: []`. Sản phẩm trả trường `images` gốc.

Backend và frontend giữ nguyên item và thứ tự service mô hình trả về: không lọc nhóm, rating, ảnh; không loại trùng, thêm item hay xếp hạng lại. LightGCN loại tương tác train. SASRecText dùng `histories.json` (train) và giữ `exclude_history` từ checkpoint; bản hiện tại là `False`, chỉ loại PAD. Không dùng `observed_histories.json` hoặc `demo_example` làm lịch sử phục vụ.

## Lịch sử tương tác — tập train LightGCN

`GET /api/recommendations/history?user_id=...&page=1&limit=10` trả `items`, `page`, `page_size`, `total`, `total_pages`. Chỉ dùng lịch sử train LightGCN cho cả ba mô hình; API không có tham số `model`.

BFF gọi `GET /v1/history?user_id=...`, nhận `parent_asin` từ dữ liệu train đã nạp trong service, cắt trang và ghép metadata PostgreSQL. Mapping dùng `user_idx → user_id`, `item_idx → parent_asin`; giữ thứ tự dòng của từng user trong train, không tính điểm, đọc lại file hoặc lấy validation/test. File train không có timestamp nên không thể hiện ngày mua hay thứ tự mới nhất. Giá là giá catalog.

Trang chủ đã đăng nhập hiển thị hàng Lịch sử tương tác ngay dưới Dành cho bạn, 5 thẻ trong khung desktop và mũi tên dịch từng sản phẩm. Bấm Xem tất cả hoặc liên kết trong tài khoản mở `/history`, 10 sản phẩm/trang; quay về từ chi tiết giữ nguyên trang. Đổi mô hình đề xuất không tải lại lịch sử; đổi hồ sơ lấy lịch sử của người mới. Khách chưa chọn hồ sơ không gọi API lịch sử. Hồ sơ lạ trả `404`, lỗi service trả `503`, lịch sử rỗng hoặc hết trang trả `200` với `items: []`.

## Home — trình bày trang chủ

Frontend gọi `GET /api/recommendations?user_id=...&model=...&limit=8&page=1` và hiển thị trực tiếp `items` thành hàng Dành cho bạn. Không còn module home ở backend.

Frontend luôn gọi products để hiển thị các hàng catalog. Đã chọn user: gọi thêm recommendations để hiển thị Dành cho bạn phía trên. Lỗi tải khuyến nghị không làm mất các hàng catalog. Nút LightGCN/SASRecText/GRU4Rec-style chỉ hiện khi đăng nhập, nhớ lựa chọn trong tab. Đổi model hủy request cũ và tải lại hàng Dành cho bạn. Bấm Xem thêm gợi ý mở recommendations, giữ model trong URL khi phân trang và quay lại từ chi tiết.

```mermaid
flowchart TD
    UI[Trang chủ] --> P[GET /api/products theo nhóm catalog]
    UI --> Q{Có hồ sơ?}
    Q -->|Có| L[GET /api/recommendations]
    P --> DB[(PostgreSQL)]
    Q -->|Có| H[GET /api/recommendations/history]
    L --> M["/v1/ranking · Mô hình đã chọn"]
    H --> T["/v1/history · Tập huấn luyện LightGCN"]
    M --> Page[Chọn các parent_asin thuộc trang cần hiển thị]
    T --> Page
    Page -->|Ghép thông tin theo thứ tự| DB
```

## Auth — hồ sơ demo

- `GET /api/auth/users?offset=...`: danh sách user thuộc mapping mô hình.
- Trang `/login` tải danh sách hồ sơ khi mở. Sau khi chọn, giao diện lưu `user_id` trong `sessionStorage` và chuyển về trang chủ.
- Đăng xuất xóa user khỏi sessionStorage rồi về `/login`; chưa có mật khẩu/JWT.

## Service mô hình nội bộ

`/health` kiểm tra sẵn sàng sau khi nạp ba model, `/v1/ranking?user_id=...&model=...` trả thứ tự ID và `/v1/users` trả danh sách hồ sơ. Frontend chỉ gọi backend, không gọi trực tiếp service mô hình.

SASRecText dùng kiến trúc từ notebook, PyTorch CPU và `best.pt` chứa cả BLaIR embedding. Vector ứng viên sau adaptor được tính một lần ở chế độ eval; ranking tính mới mỗi request. Không tải BLaIR, không chạy training và không dùng Redis khi phục vụ.

GRU4Rec-style nạp `best_model.pt`, `item_mapping.json`, `data_config.json` và `train.parquet` từ `ml/artifacts/gru4rec-style/`. History phục vụ lấy mẫu train cuối theo `history_length_original`, rồi timestamp; ghép thêm target đã quan sát và giữ 50 item cuối. Không đọc validation/test. Giữ nguyên thứ tự mô hình, không loại history; cột điểm 0 ứng với item ID 1 vì PAD không nằm trong ứng viên. Bằng điểm ưu tiên item ID nhỏ.
