# Luồng API của website

Đối chiếu code ngày 03/12/2026. Tất cả API bên dưới dùng GET.

## Vì sao có bốn API dưới recommendations?

| API | Khi nào gọi? | Có tính điểm model? |
|---|---|---|
| `/api/recommendations/demo-settings` | Khi provider hồ sơ được mount, thường lúc mở hoặc tải lại website | Không; chỉ đọc cờ bật demo |
| `/api/recommendations/demo-users?offset=` | Mở menu tài khoản hoặc chuyển trang hồ sơ khi demo được bật | Không; nạp model nếu cần và đọc user mapping |
| `/api/recommendations/home?user_id=` | Trang chủ có hồ sơ demo, hoặc đổi hồ sơ tại trang chủ | Có; trả các hàng, tối đa 8 sản phẩm/hàng |
| `/api/recommendations?user_id=&page=&limit=24` | Mở trang Dành cho bạn hoặc chuyển trang | Có; trả danh sách phẳng có phân trang |

Hai API đầu phục vụ chế độ demo; hai API sau phục vụ kết quả khuyến nghị. Chúng đang cùng prefix nên nhìn giống bốn API tính khuyến nghị.

## Luồng giao diện đang triển khai

```mermaid
flowchart TD
    A["Mở website"] --> S["GET /api/recommendations/demo-settings"]
    S --> Q{"Có hồ sơ demo đang chọn?"}
    Q -->|"Không"| C["GET /api/products?group=...&page_size=8"]
    C --> G["Trang chủ catalog: mỗi nhóm một hàng"]
    Q -->|"Có"| H["GET /api/recommendations/home?user_id=..."]
    H --> P["Trang chủ: Dành cho bạn và hàng danh mục"]
    S -->|"Mở menu, demo được bật"| U["GET /api/recommendations/demo-users?offset=..."]
    U -->|"Chọn hồ sơ tại trang chủ"| H
    P -->|"Xem thêm gợi ý"| R["GET /api/recommendations?user_id=...&page=...&limit=24"]
    G -->|"Xem tất cả"| L["GET /api/products?group=...&page=...&page_size=24"]
    P -->|"Xem tất cả danh mục: còn sai luồng"| L
    L --> F["GET /api/products/categories: dữ liệu bộ lọc"]
    G -->|"Chọn sản phẩm"| D["GET /api/products/{parent_asin}"]
    P -->|"Chọn sản phẩm"| D
    R -->|"Chọn sản phẩm"| D
    L -->|"Chọn sản phẩm"| D
```

Các mũi tên thể hiện hành động giao diện, không phải API gọi API. API catalog và danh mục bộ lọc trên trang Khám phá được tải độc lập.

- Mở website với hồ sơ đã lưu sẽ đi thẳng vào nhánh cá nhân.
- Danh sách khách gọi API sản phẩm cho từng nhóm, hiện tối đa 9 request.
- Tìm kiếm trong header mở trang Khám phá và gọi `/api/products?q=...`.
- Chọn hoặc đổi hồ sơ lưu `user_id` vào sessionStorage. Giao diện không có nút đăng xuất và không có API login/logout.
- Hồ sơ ngoài model hiển thị thông báo và kết quả khuyến nghị rỗng.

## Luồng giữa hai service

```mermaid
sequenceDiagram
    participant UI as React
    participant API as Catalog API / BFF
    participant REC as Recommendation Service
    participant R as Redis
    participant DB as PostgreSQL
    UI->>API: API trang chủ / danh sách khuyến nghị
    API->>REC: GET /v1/ranking?user_id=...
    REC->>R: Đọc thứ tự theo user và phiên bản artifact
    alt Cache miss hoặc Redis lỗi
        REC->>REC: LightGCN tính điểm, loại train, xếp hạng
        REC->>R: Lưu cache nếu Redis khả dụng
    end
    REC-->>API: parent_asins (null nếu ID lạ)
    API->>DB: Trang danh sách: cắt trang trước; trang chủ: chọn hàng theo nhóm
    DB-->>API: Metadata đúng thứ tự parent_asin
    API-->>UI: Response hiện có, không đổi URL frontend
```

`GET /api/recommendations/demo-users` gọi `GET /v1/users?offset=...` ở service
khuyến nghị. Demo-settings nằm tại backend. Khách không gọi service khuyến nghị.
Nếu service khuyến nghị lỗi/timeout, API cá nhân hóa trả 503; catalog vẫn chạy.

## Điểm cần sửa và cách tổ chức dễ hiểu hơn

**Còn sai luồng:** “Xem tất cả” ở hàng danh mục cá nhân đang mở catalog, mất thứ tự model. Hành vi cần có là gọi API khuyến nghị với bộ lọc nhóm, lọc trước phân trang và giữ nguyên thứ tự. API hiện chưa hỗ trợ tham số nhóm này.

**Đề xuất tên endpoint, chưa áp dụng:**

- `/api/demo/settings` và `/api/demo/users`: cấu hình và chọn hồ sơ.
- Giữ `/api/recommendations/home`: dữ liệu trang chủ cá nhân.
- Giữ `/api/recommendations`: danh sách cá nhân có phân trang.

Không cần gộp hai endpoint khuyến nghị chỉ để giảm số URL: một endpoint trả nhiều hàng, endpoint kia trả một danh sách phân trang. Ưu tiên sửa điều hướng “Xem tất cả” trước khi đổi tên API.

## Mã nguồn

- [Hồ sơ và menu tài khoản](../frontend/src/DemoProfile.tsx)
- [Trang chủ khách](../frontend/src/products/CatalogHome.tsx)
- [Trang chủ cá nhân](../frontend/src/products/HomePage.tsx)
- [Danh sách khuyến nghị](../frontend/src/products/RecommendationListPage.tsx)
- [Router khuyến nghị](../backend/app/recommendations/router.py)
- [Router trang chủ](../backend/app/home/router.py)
