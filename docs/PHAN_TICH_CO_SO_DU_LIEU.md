# Phân tích và thiết kế cơ sở dữ liệu

> Bản đề xuất để xem xét, ngày 03/12/2026. Hiện hệ thống chỉ có bảng `products`; `users` và `reviews` bên dưới **chưa được tạo**.

## 1. Mục tiêu

Cơ sở dữ liệu phục vụ ba nhu cầu:

- Duyệt, tìm kiếm và xem chi tiết sản phẩm.
- Hiển thị review theo sản phẩm.
- Xem lịch sử đánh giá của một hồ sơ demo.

Khuyến nghị vẫn lấy thứ tự từ LightGCN. Thêm bảng review không đồng nghĩa huấn luyện lại model, bổ sung đăng nhập hoặc tự động cá nhân hóa cho người dùng mới.

## 2. Nguồn dữ liệu

| Nguồn | Vai trò |
|---|---|
| `ml/metadata/meta_Video_Games.jsonl` | Thông tin sản phẩm |
| `ml/metadata/Video_Games.jsonl` | Review của người dùng |
| `ml/artifacts/lightgcn/user_mapping.parquet` | Người dùng có trong model |
| `ml/artifacts/lightgcn/item_mapping.parquet` | Sản phẩm có trong model |
| `ml/artifacts/lightgcn/train_interactions.parquet` | Tương tác train cần loại khi khuyến nghị |

Đã đọc mẫu **1.000 dòng đầu** của file review, ghi nhận:

- Có `rating, title, text, images, asin, parent_asin, user_id, timestamp, helpful_vote, verified_purchase`.
- Rating trong mẫu nằm trong khoảng 1–5; timestamp là số nguyên dạng mili giây Unix.
- Mẫu không có `review_id`, tên người dùng, email hoặc mật khẩu.
- Có 5 dòng vượt quá lần xuất hiện đầu tiên của cặp `(user_id, parent_asin)`. Chưa kết luận các dòng này là review trùng hay review khác nhau.

Đây là kết quả khảo sát mẫu, chưa phải thống kê toàn bộ file. Trước khi nhập cần kiểm tra toàn bộ dữ liệu về trường thiếu, giá trị sai và sản phẩm không có metadata.

## 3. Mô hình quan hệ đã triển khai

```mermaid
erDiagram
    USERS ||--o{ REVIEWS : "viet"
    PRODUCTS ||--o{ REVIEWS : "nhan"

    USERS {
        text user_id PK
    }

    PRODUCTS {
        text parent_asin PK
        text title
        text store
        text main_category
        numeric average_rating
        integer rating_number
        numeric price
        jsonb categories
        jsonb features
        jsonb description
        jsonb images
        jsonb details
        text catalog_group
    }

    REVIEWS {
        bigint review_id PK
        text source_key UK
        text user_id FK
        text parent_asin FK
        numeric rating
        text title
        text text
        timestamptz reviewed_at
        integer helpful_vote
        boolean verified_purchase
    }
```

- Một người dùng có thể viết nhiều review.
- Một sản phẩm có thể nhận nhiều review.
- Mỗi review thuộc một người dùng và một sản phẩm.
- `reviews` liên kết người dùng với sản phẩm; không cần thêm bảng nối cho cùng nghiệp vụ.

**Chỉ dùng `parent_asin` để nối sản phẩm.** `asin` trong file review là định danh biến thể, không dùng làm khóa ngoại và không đưa vào thiết kế tối thiểu này.

## 4. Các bảng

### 4.1. products — đã triển khai

Định nghĩa chính thức nằm trong [backend/schema.sql](../backend/schema.sql).

| Trường | Kiểu PostgreSQL | Ràng buộc/ý nghĩa |
|---|---|---|
| `parent_asin` | TEXT | Khóa chính, không rỗng |
| `title` | TEXT | NOT NULL; tên rỗng được lớp trình bày thay bằng mã sản phẩm |
| `store` | TEXT | Có thể NULL |
| `main_category` | TEXT | Danh mục gốc, có thể NULL |
| `average_rating` | NUMERIC(3,2) | NOT NULL, từ 0 đến 5 |
| `rating_number` | INTEGER | NOT NULL, không âm |
| `price` | NUMERIC | Không âm hoặc NULL; giao diện đang hiển thị USD |
| `categories` | JSONB | NOT NULL, mảng danh mục từ metadata |
| `features`, `description`, `images` | JSONB | NOT NULL, mỗi trường là một mảng |
| `details` | JSONB | NOT NULL, đối tượng thông số |
| `catalog_group` | TEXT | Cột generated stored; nhóm hiển thị suy ra từ metadata, có thể NULL |

`main_category`, `categories` và `catalog_group` có mục đích khác nhau. Website dùng `catalog_group` để dựng các hàng Switch, PlayStation, tay cầm…; không sửa danh mục gốc.

Không thêm lại `quality_score` hoặc `home_eligible`. Catalog không cần ngưỡng rating hay số review để quyết định sản phẩm được xuất hiện.

### 4.2. users — đã tạo và nhập dữ liệu

| Trường | Kiểu PostgreSQL | Ràng buộc/ý nghĩa |
|---|---|---|
| `user_id` | TEXT | Khóa chính, không rỗng; giữ nguyên ID từ dữ liệu Amazon |

Một bảng chỉ có khóa chính vẫn có ích: đây là nơi quản lý định danh hồ sơ và làm đích tham chiếu của review. Chưa cần `name`, `email`, `password`, vai trò hoặc trạng thái đăng nhập.

Nguồn ID có thể lấy từ các review được chấp nhận nhập và từ user mapping của model. Không yêu cầu mọi user phải có review trong phần catalog đã nhập.

**Có trong bảng users không đồng nghĩa có trong model.** Bộ chọn hồ sơ dùng để demo khuyến nghị vẫn phải giới hạn theo mapping của model hiện hành. Không lưu `user_idx` thành thuộc tính cố định của user vì chỉ số này phụ thuộc phiên bản artifact.

### 4.3. reviews — đã tạo và nhập dữ liệu

| Trường | Kiểu PostgreSQL | Ràng buộc/ý nghĩa |
|---|---|---|
| `review_id` | BIGINT GENERATED ALWAYS AS IDENTITY | Khóa chính nội bộ do PostgreSQL tạo |
| `source_key` | TEXT | NOT NULL, UNIQUE; nhận diện dòng nguồn để nhập lại không tạo bản sao |
| `user_id` | TEXT | NOT NULL, khóa ngoại tới `users.user_id` |
| `parent_asin` | TEXT | NOT NULL, khóa ngoại tới `products.parent_asin` |
| `rating` | NUMERIC(3,2) | NOT NULL, CHECK từ 1 đến 5 |
| `title` | TEXT | Tiêu đề review; có thể NULL nếu nguồn thiếu |
| `text` | TEXT | Nội dung review; có thể NULL nếu nguồn thiếu |
| `reviewed_at` | TIMESTAMPTZ | NOT NULL; thời điểm review từ timestamp nguồn |
| `helpful_vote` | INTEGER | NOT NULL, không âm |
| `verified_purchase` | BOOLEAN | NOT NULL; lấy nguyên giá trị nguồn |

`review_id` không tồn tại trong file nguồn; nó chỉ định danh bản ghi sau khi nhập.

`source_key` là trường kỹ thuật để importer nhận ra cùng một dòng khi chạy lại. Phương án đơn giản: mã phiên bản file bất biến kết hợp số dòng. Có thể dùng checksum của file làm mã phiên bản. Cách này chống nhập lại **cùng phiên bản file**, không tự nhận diện review trùng giữa hai bản dữ liệu khác nhau.

Không đặt UNIQUE cho `(user_id, parent_asin)` hoặc `(user_id, parent_asin, reviewed_at)` khi chưa xác minh toàn bộ nguồn. Cũng không tự gộp hai review chỉ vì cùng nội dung.

Ảnh review chưa nằm trong phạm vi hiển thị hiện tại; giữ trong file nguồn, chưa cần cột `reviews.images`. Ảnh sản phẩm trong `products.images` vẫn được giữ.

## 5. Ràng buộc và index

| Thành phần | Thiết kế | Mục đích |
|---|---|---|
| Khóa chính sản phẩm | `products(parent_asin)` | Tra chi tiết và ghép kết quả model |
| Index catalog hiện có | `products(catalog_group, parent_asin)` | Lọc nhóm, thứ tự ổn định |
| Khóa chính user | `users(user_id)` | Định danh hồ sơ |
| Khóa chính review | `reviews(review_id)` | Định danh từng review |
| Khóa nguồn duy nhất | `reviews(source_key)` | Tránh nhập lại cùng dòng nguồn |
| Index review theo sản phẩm | `reviews(parent_asin, reviewed_at DESC, review_id DESC)` | Review mới nhất của sản phẩm |
| Index review theo user | `reviews(user_id, reviewed_at DESC, review_id DESC)` | Lịch sử review của hồ sơ |

Các index review cũng hỗ trợ tra cứu theo khóa ngoại. `review_id` làm tiêu chí phụ khi nhiều review có cùng thời gian.

Khóa ngoại dùng `ON DELETE RESTRICT`: không tự xóa lịch sử review khi xóa sản phẩm hoặc người dùng. Website chưa có nghiệp vụ xóa các đối tượng này.

Tên, giá và thông số sản phẩm không sao chép vào review; lấy từ `products` khi cần. Cách này tránh phải đồng bộ nhiều bản thông tin sản phẩm.

## 6. Luồng nhập dữ liệu đề xuất

```mermaid
flowchart TD
    P["Metadata sản phẩm"] --> DBP["Nhập products"]
    R["Đọc từng dòng review"] --> V{"Dữ liệu hợp lệ và có sản phẩm?"}
    V -->|"Không"| E["Ghi báo cáo dòng chưa nhập và lý do"]
    V -->|"Có"| U["Thêm user_id nếu chưa có"]
    U --> I["Nhập reviews theo source_key"]
    DBP --> V
    I --> C["Đối soát số dòng nhập, đã có và chưa nhập"]
```

1. Nhập sản phẩm trước, bảo đảm `parent_asin` hợp lệ.
2. Đọc JSONL theo luồng và xử lý từng lô; không nạp toàn bộ file vào RAM.
3. Kiểm tra ID, rating, timestamp, số phiếu hữu ích và kiểu boolean.
4. Chuyển timestamp bằng đơn vị mili giây, ví dụ `to_timestamp(timestamp / 1000.0)`.
5. Với sản phẩm chưa có trong catalog: ghi nhận để đối soát, không tạo sản phẩm giả và không bỏ âm thầm.
6. Thêm user rồi review trong transaction của từng lô.
7. Khi gặp `source_key` đã có, bỏ qua dòng đã nhập. Nếu file thay đổi phiên bản, cần đối soát riêng trước khi nhập tiếp.

File nguồn hiện không cung cấp currency cho từng review và review không phải giao dịch mua hàng. Không suy ra giá mua, số lượng mua hoặc đơn hàng từ review.

Hiện importer sản phẩm còn thiếu; cần khôi phục luồng nhập sản phẩm trước khi triển khai nhập review cho một database mới.

## 7. Những luồng có thể bổ sung sau khi có bảng

| Nghiệp vụ | Dữ liệu sử dụng | Thứ tự đề xuất |
|---|---|---|
| Review trên trang chi tiết | Lọc `reviews.parent_asin` | `reviewed_at DESC, review_id DESC` |
| Lịch sử review của hồ sơ | Lọc `reviews.user_id`, ghép `products` | Mới nhất trước |
| Danh sách hồ sơ có khuyến nghị | ID thuộc mapping model; có thể đối chiếu `users` | Giữ quy tắc bộ chọn demo hiện tại |

Đây là chức năng đề xuất, chưa có endpoint hoặc giao diện review trong hệ thống hiện tại.

`products.average_rating` và `products.rating_number` tiếp tục giữ thống kê từ metadata. Số review thực tế đã nhập có thể khác do khác phiên bản dữ liệu, bản ghi thiếu hoặc phạm vi nhập. Không tự ghi đè hai trường này bằng AVG/COUNT của tập review đã nhập.

## 8. Quan hệ với LightGCN

```text
user_id → user_mapping → user embedding
item_idx → item_mapping → parent_asin → products
```

Bảng `reviews` phục vụ nội dung và lịch sử đánh giá; model hiện dùng embedding và các file tương tác đã chuẩn bị.

- Không lấy tất cả review của user để loại item khỏi khuyến nghị.
- Chỉ loại item thuộc `train_interactions.parquet`; validation/test vẫn dành cho đánh giá.
- Chưa gán `split=train/val/test` cho review bằng suy đoán. Dữ liệu đã xử lý của model có thể gộp nhiều review thành một tương tác.
- Nhập review mới không làm embedding tự thay đổi.
- Chưa lưu điểm LightGCN hoặc kết quả xếp hạng vào PostgreSQL.
- Redis cache thứ tự khuyến nghị; không lưu dữ liệu users/reviews thay PostgreSQL.

## 9. Trạng thái triển khai

**Giữ:** bảng sản phẩm hiện tại và artifact LightGCN.

**Đã bổ sung:** `users`, `reviews`, khóa ngoại và index phục vụ hai hướng xem review.

**Đã nhập ngày 04/12/2026:** 4.624.614 review và 2.766.656 user bằng `python -m backend.import_reviews`. Toàn bộ 4.624.615 dòng nguồn đã được kiểm tra; dòng 1.722.913 có `helpful_vote = -1` bị loại. Không có review thiếu sản phẩm tương ứng.

Lượt chạy tiếp bỏ qua 4.354.999 review đã có và thêm 269.615 review. Tổng số đã được đối chiếu trực tiếp trong PostgreSQL; 137.269 sản phẩm được giữ nguyên. Báo cáo local: `work/review-import/20261204-finish/` (không đưa lên Git).

**Chưa thực hiện:** API/giao diện review.

**Chưa bổ sung:** tài khoản xác thực, thông tin cá nhân giả, bảng đơn hàng, tính lại rating tổng hợp, huấn luyện online.

Importer kiểm tra toàn bộ dòng nguồn và chống nhập lại theo SHA-256 file + số dòng; không gộp các review ở những dòng khác nhau chỉ vì trùng nội dung.

Schema nằm trong `backend/schema.sql` và đã áp dụng vào database hiện tại. Kiểm thử backend đạt 42 test, gồm khóa ngoại, dữ liệu không hợp lệ, trùng source_key và quy tắc không xóa dây chuyền. Dữ liệu sản phẩm hiện có được giữ nguyên. Sau tối ưu bỏ qua dòng đã nhập, 10 kiểm thử importer đều đạt, gồm kiểm thử PostgreSQL và nhập lại không nhân đôi dữ liệu.
