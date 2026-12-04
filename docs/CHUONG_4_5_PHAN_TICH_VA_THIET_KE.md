# CHƯƠNG 4

> Cập nhật luồng hiện tại: `/api/home` chỉ đóng gói trang đầu từ recommendations; đã bỏ chia khuyến nghị theo danh mục và `home/repository.py`. Các mô tả chia hàng theo nhóm bên dưới là thiết kế cũ. Xem [luồng API hiện tại](LUONG_API.md).
# PHÂN TÍCH HỆ THỐNG

> Cập nhật triển khai: LightGCN và Redis đã chuyển sang Recommendation Service độc lập; backend giữ catalog/BFF. Các sơ đồ lớp dưới đây thể hiện trách nhiệm logic; sơ đồ triển khai hiện tại xem [MICROSERVICES.md](MICROSERVICES.md).

> **Hướng tiếp cận:** Hệ thống được phân tích theo **phương pháp hướng đối tượng** (Object-Oriented Analysis) với ngôn ngữ mô hình hóa thống nhất UML. Giai đoạn phân tích tập trung làm rõ *hệ thống cần làm gì* (mô hình hóa yêu cầu), *các thành phần tương tác với nhau như thế nào* (mô hình hóa hành vi) và *những khái niệm dữ liệu cốt lõi nào tồn tại trong miền bài toán* (mô hình hóa cấu trúc), độc lập với chi tiết cài đặt cụ thể.

---

## 4.1 Mô hình hóa yêu cầu hệ thống

### 4.1.1 Xác định các ca sử dụng (Use Case)

Hệ thống thương mại điện tử khám phá sản phẩm trò chơi điện tử và phụ kiện (Video Games) tích hợp mô hình khuyến nghị LightGCN cần đáp ứng hai nhóm nhu cầu chính: (1) cho phép người dùng phổ thông (khách) duyệt, tìm kiếm, lọc và xem chi tiết danh mục sản phẩm; (2) cho phép người dùng trải nghiệm chế độ cá nhân hóa thông qua việc chọn hồ sơ người dùng có sẵn trong tập dữ liệu để nhận danh sách sản phẩm gợi ý theo thứ tự ưu tiên của mô hình.

Từ mục tiêu trên, các yêu cầu chức năng cốt lõi của hệ thống được mô hình hóa thành 5 ca sử dụng (UC) quan trọng trong Bảng 4.1.

*Bảng 4.1: Danh sách các ca sử dụng (Use Case) quan trọng của hệ thống*

| Mã UC | Tên Use Case | Tác nhân | Mô tả yêu cầu chức năng |
|---|---|---|---|
| **UC01** | Duyệt danh mục sản phẩm | Người truy cập | Hiển thị trang chủ gồm các hàng sản phẩm phân theo từng nhóm danh mục (tối đa 9 nhóm, mỗi nhóm hiển thị một số lượng sản phẩm đại diện) khi chưa chọn hồ sơ cá nhân hóa. |
| **UC02** | Tìm kiếm sản phẩm | Người truy cập | Cho phép tìm kiếm sản phẩm theo từ khóa tên, lọc theo danh mục gốc hoặc nhóm sản phẩm, hỗ trợ phân trang danh sách kết quả. |
| **UC03** | Xem chi tiết sản phẩm | Người truy cập | Hiển thị đầy đủ thông tin của một sản phẩm theo mã định danh duy nhất: hình ảnh, giá bán, điểm đánh giá, số lượt đánh giá, mô tả, tính năng nổi bật và thông số kỹ thuật. |
| **UC04** | Chọn hồ sơ người dùng | Người truy cập | Cho phép duyệt danh sách mã hồ sơ người dùng có trong dữ liệu mô hình (tải theo từng lô) và chọn hoặc chuyển đổi hồ sơ để kích hoạt chế độ cá nhân hóa. |
| **UC05** | Xem khuyến nghị sản phẩm | Người truy cập | Tính toán và hiển thị các sản phẩm gợi ý cho hồ sơ đã chọn theo thứ tự xếp hạng của mô hình LightGCN, bao gồm các hàng gợi ý trên trang chủ (“Dành cho bạn” và theo nhóm danh mục) và danh sách gợi ý đầy đủ có phân trang. |

---

### 4.1.2 Tìm kiếm và mô tả các tác nhân (Actor)

Vì hệ thống tập trung vào bài toán khám phá sản phẩm và trải nghiệm gợi ý cá nhân hóa (không có trang quản trị nội bộ), hệ thống chỉ có một tác nhân chính duy nhất tương tác trực tiếp là **Người truy cập** (Bảng 4.2).

*Bảng 4.2: Mô tả tác nhân của hệ thống*

| Tác nhân | Phân loại | Vai trò và phạm vi tương tác |
|---|---|---|
| **Người truy cập (User)** | Tác nhân chính (Primary Actor) | Người dùng tương tác trực tiếp với hệ thống qua giao diện web. Người truy cập có thể sử dụng ở trạng thái *Khách* (duyệt danh mục, tìm kiếm, lọc, xem chi tiết sản phẩm) hoặc chọn một *Hồ sơ người dùng* có sẵn để nhận các gợi ý cá nhân hóa từ mô hình LightGCN. |

---

### 4.1.3 Mô tả và xây dựng kịch bản cho các UC quan trọng

#### Kịch bản 1: UC01 – Duyệt danh mục sản phẩm

*Bảng 4.3: Đặc tả kịch bản UC01 – Duyệt danh mục sản phẩm*

| Thành phần | Nội dung |
|---|---|
| **Tên Use Case** | Duyệt danh mục sản phẩm (UC01) |
| **Tác nhân** | Người truy cập |
| **Tiền điều kiện** | Người dùng chưa chọn hồ sơ trải nghiệm nào; hệ thống và kho dữ liệu sản phẩm đang hoạt động. |
| **Hậu điều kiện** | Trang chủ hiển thị các hàng sản phẩm theo từng nhóm danh mục có dữ liệu. |
| **Luồng sự kiện chính** | 1. Người truy cập mở trang chủ của hệ thống.<br>2. Hệ thống kiểm tra trạng thái cấu hình chế độ hồ sơ trải nghiệm.<br>3. Khi chưa có hồ sơ được chọn, hệ thống truy xuất danh sách sản phẩm đại diện (tối đa 8 sản phẩm/nhóm) cho từng nhóm danh mục.<br>4. Hệ thống trình bày từng nhóm thành một hàng ngang kèm liên kết “Xem tất cả” để mở rộng danh sách nhóm đó. |
| **Luồng thay thế / Ngoại lệ** | - **Nhóm không có dữ liệu:** Hệ thống bỏ qua không hiển thị hàng của nhóm rỗng.<br>- **Lỗi tải một nhóm:** Hệ thống hiển thị thông báo lỗi cục bộ và cho phép thử tải lại nhóm đó mà không ảnh hưởng tới các nhóm khác. |

#### Kịch bản 2: UC02 – Tìm kiếm sản phẩm

*Bảng 4.4: Đặc tả kịch bản UC02 – Tìm kiếm sản phẩm*

| Thành phần | Nội dung |
|---|---|
| **Tên Use Case** | Tìm kiếm sản phẩm (UC02) |
| **Tác nhân** | Người truy cập |
| **Tiền điều kiện** | Không yêu cầu chọn hồ sơ trải nghiệm. |
| **Hậu điều kiện** | Hiển thị danh sách sản phẩm thỏa mãn tiêu chí tìm kiếm/lọc theo từng trang. |
| **Luồng sự kiện chính** | 1. Người truy cập nhập từ khóa tìm kiếm hoặc chọn bộ lọc danh mục/nhóm sản phẩm.<br>2. Hệ thống nạp danh sách các danh mục gốc khả dụng để hiển thị trên bộ lọc.<br>3. Hệ thống chuẩn hóa chuỗi tìm kiếm (xử lý các ký tự đặc biệt) và truy vấn tập sản phẩm khớp điều kiện.<br>4. Hệ thống tính tổng số kết quả, chia trang (mặc định 24 sản phẩm/trang) và hiển thị lưới sản phẩm kèm thanh điều hướng trang. |
| **Luồng thay thế / Ngoại lệ** | - **Không có sản phẩm khớp:** Hệ thống thông báo không tìm thấy kết quả và gợi ý điều chỉnh bộ lọc.<br>- **Tham số phân trang/lọc không hợp lệ:** Hệ thống từ chối yêu cầu và thông báo lỗi dữ liệu đầu vào. |

#### Kịch bản 3: UC03 – Xem chi tiết sản phẩm

*Bảng 4.5: Đặc tả kịch bản UC03 – Xem chi tiết sản phẩm*

| Thành phần | Nội dung |
|---|---|
| **Tên Use Case** | Xem chi tiết sản phẩm (UC03) |
| **Tác nhân** | Người truy cập |
| **Tiền điều kiện** | Người dùng chọn một sản phẩm bất kỳ từ trang chủ, trang tìm kiếm hoặc danh sách gợi ý. |
| **Hậu điều kiện** | Trang chi tiết sản phẩm hiển thị đầy đủ thông tin tương ứng với mã sản phẩm. |
| **Luồng sự kiện chính** | 1. Người truy cập nhấn chọn một thẻ sản phẩm.<br>2. Hệ thống gửi yêu cầu truy xuất thông tin chi tiết theo mã định danh sản phẩm (`parent_asin`).<br>3. Hệ thống lấy thông tin từ kho dữ liệu, chuẩn hóa danh sách hình ảnh và tên hiển thị.<br>4. Hệ thống hiển thị thư viện ảnh, giá bán (định dạng USD), điểm đánh giá, mô tả, đặc điểm nổi bật và bảng thông số kỹ thuật. |
| **Luồng thay thế / Ngoại lệ** | - **Sản phẩm không tồn tại:** Hệ thống thông báo không tìm thấy sản phẩm.<br>- **Thiếu giá hoặc ảnh:** Nếu thiếu giá, hiển thị trạng thái “Chưa có giá”; nếu thiếu/lỗi ảnh, hiển thị ảnh giữ chỗ mặc định. |

#### Kịch bản 4: UC04 – Chọn hồ sơ người dùng

*Bảng 4.6: Đặc tả kịch bản UC04 – Chọn hồ sơ người dùng*

| Thành phần | Nội dung |
|---|---|
| **Tên Use Case** | Chọn hồ sơ người dùng (UC04) |
| **Tác nhân** | Người truy cập |
| **Tiền điều kiện** | Chức năng hồ sơ trải nghiệm được bật trong cấu hình hệ thống. |
| **Hậu điều kiện** | Mã định danh hồ sơ (`user_id`) được ghi nhận cho phiên làm việc; dữ liệu hiển thị được làm mới theo hồ sơ vừa chọn. |
| **Luồng sự kiện chính** | 1. Người truy cập mở trình đơn chọn hồ sơ trên thanh điều hướng.<br>2. Hệ thống truy xuất danh sách mã người dùng hợp lệ từ ánh xạ của mô hình khuyến nghị (phân lô tối đa 50 mã mỗi lần tải).<br>3. Người truy cập cuộn hoặc tải thêm danh sách để chọn một `user_id`.<br>4. Hệ thống lưu `user_id` vào phiên làm việc hiện tại và tự động kích hoạt luồng tải dữ liệu cá nhân hóa (**UC05**). |
| **Luồng thay thế / Ngoại lệ** | - **Chức năng hồ sơ bị tắt:** Hệ thống ẩn trình đơn chọn hồ sơ và từ chối các yêu cầu truy vấn danh sách hồ sơ.<br>- **Hồ sơ không thuộc mô hình:** Nếu mã hồ sơ không có trong ánh xạ mô hình, hệ thống không trộn dữ liệu phổ biến thay thế mà trả về danh sách gợi ý rỗng kèm thông báo trạng thái. |

#### Kịch bản 5: UC05 – Xem khuyến nghị sản phẩm

*Bảng 4.7: Đặc tả kịch bản UC05 – Xem khuyến nghị sản phẩm*

| Thành phần | Nội dung |
|---|---|
| **Tên Use Case** | Xem khuyến nghị sản phẩm (UC05) |
| **Tác nhân** | Người truy cập |
| **Tiền điều kiện** | Đã có một hồ sơ người dùng (`user_id`) được chọn; mô hình LightGCN đã được nạp hợp lệ. |
| **Hậu điều kiện** | Trang chủ hiển thị hàng “Dành cho bạn” và các hàng danh mục theo thứ tự điểm dự đoán giảm dần của mô hình; người dùng có thể mở rộng xem toàn bộ danh sách gợi ý theo trang. |
| **Luồng sự kiện chính** | 1. Hệ thống tiếp nhận `user_id` hiện tại.<br>2. Bộ máy suy luận LightGCN tính điểm tương thích giữa vector đặc trưng người dùng và toàn bộ vector sản phẩm.<br>3. Hệ thống loại bỏ các sản phẩm người dùng đã tương tác trong tập huấn luyện (*train*), sau đó sắp xếp giảm dần theo điểm dự đoán.<br>4. Hệ thống ghép mã sản phẩm (`parent_asin`) với thông tin chi tiết trong cơ sở dữ liệu, bỏ qua các sản phẩm thiếu dữ liệu mô tả và giữ nguyên thứ tự xếp hạng của mô hình.<br>5. Tại trang chủ, hệ thống dựng hàng “Dành cho bạn” và các hàng danh mục cá nhân hóa (tối đa 8 sản phẩm/hàng).<br>6. Khi người dùng chọn “Xem thêm gợi ý”, hệ thống hiển thị toàn bộ danh sách khuyến nghị theo từng trang (24 sản phẩm/trang). |
| **Luồng thay thế / Ngoại lệ** | - **Quy tắc tách bạch dữ liệu:** Hệ thống chỉ sử dụng tập tương tác huấn luyện (*train*) để lọc bỏ sản phẩm đã thấy; tập kiểm định (*validation*) và kiểm thử (*test*) không được sử dụng trong quá trình phục vụ trực tuyến.<br>- **Mô hình chưa sẵn sàng:** Hệ thống thông báo dịch vụ khuyến nghị tạm thời gián đoạn. |

---

### 4.1.4 Xây dựng biểu đồ Use Case

Biểu đồ Use Case tổng quát của hệ thống được minh họa tại Hình 4.1.

```mermaid
flowchart LR
    Visitor(["Người truy cập"])

    subgraph System ["Hệ thống Khám phá Sản phẩm & Khuyến nghị LightGCN"]
        UC01(["UC01: Duyệt danh mục sản phẩm"])
        UC02(["UC02: Tìm kiếm sản phẩm"])
        UC03(["UC03: Xem chi tiết sản phẩm"])
        UC04(["UC04: Chọn hồ sơ người dùng"])
        UC05(["UC05: Xem khuyến nghị sản phẩm"])
    end

    Visitor --- UC01
    Visitor --- UC02
    Visitor --- UC03
    Visitor --- UC04
    Visitor --- UC05

    UC05 -.->|"«include»"| UC04
```

*Hình 4.1: Biểu đồ Use Case tổng quát của hệ thống*

---

## 4.2 Mô hình hóa hành vi của hệ thống

Hành vi động của hệ thống được mô tả thông qua các biểu đồ tuần tự (Sequence Diagram) thể hiện sự trao đổi thông điệp giữa các đối tượng khái niệm: `Giao diện người dùng`, `Bộ điều khiển`, `Dịch vụ khuyến nghị`, `Mô hình LightGCN` và `Kho dữ liệu`.

### 4.2.1 Biểu đồ tuần tự cho UC01 – Duyệt danh mục sản phẩm

```mermaid
sequenceDiagram
    actor U as Người truy cập
    participant UI as Giao diện Trang chủ
    participant Ctrl as Bộ điều khiển Sản phẩm
    participant Repo as Kho dữ liệu

    U->>UI: Truy cập trang chủ (trạng thái Khách)
    UI->>Ctrl: Kiểm tra cấu hình chế độ demo
    Ctrl-->>UI: Cho phép chế độ demo (chưa chọn hồ sơ)
    loop Với từng nhóm trong 9 nhóm danh mục
        UI->>Ctrl: Yêu cầu danh sách sản phẩm theo nhóm (giới hạn 8)
        Ctrl->>Repo: Truy vấn sản phẩm thuộc nhóm, sắp xếp ổn định
        Repo-->>Ctrl: Danh sách bản ghi sản phẩm
        Ctrl-->>UI: Trả về tối đa 8 sản phẩm
    end
    UI-->>U: Hiển thị các hàng sản phẩm theo nhóm
```

*Hình 4.2: Biểu đồ tuần tự cho UC01 – Duyệt danh mục sản phẩm*

### 4.2.2 Biểu đồ tuần tự cho UC04 & UC05 – Chọn hồ sơ người dùng và xem khuyến nghị sản phẩm

```mermaid
sequenceDiagram
    actor U as Người truy cập
    participant UI as Giao diện Hồ sơ & Trang chủ
    participant RecCtrl as Bộ điều khiển Khuyến nghị
    participant HomeSvc as Dịch vụ Trang chủ
    participant Model as Mô hình LightGCN
    participant Repo as Kho dữ liệu

    U->>UI: Mở trình đơn chọn hồ sơ
    UI->>RecCtrl: Yêu cầu danh sách hồ sơ (offset=0, limit=50)
    RecCtrl->>Model: Lấy danh sách user_id từ ánh xạ mô hình
    Model-->>RecCtrl: Danh sách user_id hợp lệ
    RecCtrl-->>UI: Trả về danh sách hồ sơ & vị trí trang tiếp theo

    U->>UI: Chọn một user_id
    UI->>UI: Lưu user_id vào phiên làm việc
    UI->>HomeSvc: Yêu cầu dữ liệu trang chủ cho user_id
    HomeSvc->>Model: Xếp hạng sản phẩm và lấy tập đã tương tác (train)
    Model->>Model: Tính tích vô hướng, loại tập train, sắp xếp giảm dần
    Model-->>HomeSvc: Danh sách mã sản phẩm theo thứ tự điểm
    HomeSvc->>Repo: Lấy thông tin sản phẩm khớp danh sách xếp hạng
    Repo-->>HomeSvc: Tập ứng viên kèm thứ tự mô hình
    HomeSvc->>HomeSvc: Dựng hàng "Dành cho bạn" và các hàng danh mục
    HomeSvc-->>UI: Trả về danh sách các hàng (sections)
    UI-->>U: Hiển thị trang chủ cá nhân hóa
```

*Hình 4.3: Biểu đồ tuần tự cho UC04 và UC05 – Chọn hồ sơ người dùng và xem khuyến nghị sản phẩm*

### 4.2.3 Biểu đồ tuần tự cho UC05 (Mở rộng) – Xem danh sách khuyến nghị phân trang

```mermaid
sequenceDiagram
    actor U as Người truy cập
    participant UI as Giao diện Danh sách Gợi ý
    participant RecSvc as Dịch vụ Khuyến nghị
    participant Model as Mô hình LightGCN
    participant Repo as Kho dữ liệu

    U->>UI: Chọn "Xem thêm gợi ý" (trang hiện tại, kích thước 24)
    UI->>RecSvc: Yêu cầu danh sách khuyến nghị phân trang cho user_id
    RecSvc->>Model: Xếp hạng sản phẩm cho user_id
    alt user_id tồn tại trong mô hình
        Model-->>RecSvc: Danh sách mã sản phẩm đã xếp hạng
        RecSvc->>Repo: Cắt trang theo thứ tự model, lấy thông tin sản phẩm
        Repo-->>RecSvc: Danh sách sản phẩm hợp lệ (tối đa 24 + 1 để kiểm tra trang sau)
        RecSvc-->>UI: Trả về trang sản phẩm, chiến lược "lightgcn", cờ còn trang sau
    else user_id không hợp lệ hoặc là Khách
        Model-->>RecSvc: Không tìm thấy hồ sơ
        RecSvc-->>UI: Trả về danh sách rỗng kèm lý do trạng thái
    end
    UI-->>U: Hiển thị lưới sản phẩm và nút chuyển trang
```

*Hình 4.4: Biểu đồ tuần tự cho UC05 – Xem danh sách khuyến nghị phân trang*

### 4.2.4 Biểu đồ tuần tự cho UC03 – Xem chi tiết sản phẩm

```mermaid
sequenceDiagram
    actor U as Người truy cập
    participant UI as Giao diện Chi tiết
    participant Ctrl as Bộ điều khiển Sản phẩm
    participant Repo as Kho dữ liệu

    U->>UI: Nhấn chọn một sản phẩm (mã parent_asin)
    UI->>Ctrl: Yêu cầu thông tin chi tiết sản phẩm
    Ctrl->>Repo: Tìm sản phẩm theo parent_asin
    alt Tìm thấy sản phẩm
        Repo-->>Ctrl: Dữ liệu sản phẩm đầy đủ
        Ctrl->>Ctrl: Chuẩn hóa ảnh đại diện và tiêu đề
        Ctrl-->>UI: Thông tin chi tiết sản phẩm
        UI-->>U: Hiển thị thư viện ảnh, giá, đánh giá, mô tả, thông số
    else Không tìm thấy sản phẩm
        Repo-->>Ctrl: Rỗng
        Ctrl-->>UI: Thông báo không tìm thấy dữ liệu
        UI-->>U: Hiển thị màn hình báo lỗi không tìm thấy
    end
```

*Hình 4.5: Biểu đồ tuần tự cho UC03 – Xem chi tiết sản phẩm*

---

## 4.3 Mô hình hóa cấu trúc

### 4.3.1 Xác định các lớp khái niệm trong miền vấn đề

Dựa trên đặc tả yêu cầu và kịch bản ca sử dụng, các lớp khái niệm thuộc miền bài toán gồm:

1. **Sản phẩm (`Product` & `ProductDetail`):** Đại diện cho mặt hàng trò chơi điện tử hoặc phụ kiện, định danh duy nhất bằng `parent_asin`. Lớp cơ sở mang thông tin tóm tắt phục vụ hiển thị dạng thẻ (tên, cửa hàng, danh mục gốc, điểm đánh giá trung bình, số lượt đánh giá, giá bán, ảnh đại diện); lớp chi tiết mở rộng thêm danh sách phân cấp danh mục, đặc điểm nổi bật, mô tả, bộ ảnh và thông số kỹ thuật.
2. **Nhóm danh mục (`CatalogGroup`):** Tập giá trị phân loại chuẩn hóa phục vụ tổ chức hiển thị trên giao diện gồm 9 nhóm: *Nintendo Switch, PlayStation, Xbox, PC, Tay cầm, Tai nghe, Bàn phím & Chuột, Thiết bị VR* và *Hệ máy cũ*.
3. **Người dùng (`User`):** Đại diện cho hồ sơ người dùng trong hệ thống dữ liệu, định danh bằng `user_id`.
4. **Đánh giá (`Review`):** Đại diện cho lượt nhận xét và chấm điểm của một người dùng đối với một sản phẩm (điểm sao từ 1–5, tiêu đề, nội dung, thời điểm đánh giá, số lượt bình chọn hữu ích, trạng thái xác nhận mua hàng).
5. **Mô hình khuyến nghị (`LightGCNModel`):** Thực thể miền chịu trách nhiệm lưu trữ biểu diễn vector của người dùng và sản phẩm, ánh xạ định danh và lịch sử tương tác huấn luyện để thực hiện suy luận xếp hạng sản phẩm phù hợp nhất cho từng người dùng.
6. **Vùng hiển thị trang chủ (`HomeSection`) & Kết quả phân trang (`PagedResult`):** Các khái niệm cấu trúc giúp nhóm kết quả sản phẩm thành từng hàng theo chủ đề hoặc từng trang dữ liệu thống nhất.

### 4.3.2 Xác định quan hệ giữa các lớp

- **Quan hệ kế thừa (Generalization):** `ProductDetail` kế thừa từ `Product` nhằm tái sử dụng các thuộc tính hiển thị cơ bản và bổ sung thông tin chuyên sâu khi xem chi tiết.
- **Quan hệ kết hợp (Association):**
  - Một `User` có thể thực hiện nhiều `Review` (`1` – `0..*`).
  - Một `Product` có thể nhận nhiều `Review` (`1` – `0..*`).
  - Một `Product` thuộc về tối đa một `CatalogGroup` (`0..1`).
- **Quan hệ hợp thành / kết tụ (Composition / Aggregation):**
  - Một `HomeSection` tập hợp một danh sách các `Product` (`0..8`).
  - Một `PagedResult` chứa một danh sách các `Product` thuộc trang hiện tại.
- **Quan hệ phụ thuộc (Dependency):** Các khối hiển thị trang chủ và danh sách gợi ý phụ thuộc vào `LightGCNModel` để nhận thứ tự xếp hạng sản phẩm theo từng `User`.

### 4.3.3 Biểu đồ lớp mức phân tích

```mermaid
classDiagram
    class CatalogGroup {
        <<enumeration>>
        SWITCH
        PLAYSTATION
        XBOX
        PC
        CONTROLLERS
        HEADSETS
        KEYBOARD_MOUSE
        VR
        RETRO
    }

    class Product {
        +parent_asin
        +title
        +store
        +main_category
        +average_rating
        +rating_number
        +price
        +image_url
    }

    class ProductDetail {
        +categories
        +features
        +description
        +images
        +details
    }

    class User {
        +user_id
    }

    class Review {
        +review_id
        +source_key
        +rating
        +title
        +text
        +reviewed_at
        +helpful_vote
        +verified_purchase
    }

    class LightGCNModel {
        +user_embeddings
        +item_embeddings
        +user_mapping
        +item_mapping
        +train_interactions
        +rank(user_id)
        +get_seen_items(user_id)
    }

    class HomeSection {
        +id
        +title
        +kind
        +description
        +href
    }

    class PagedResult {
        +page
        +page_size
        +total
        +has_more
    }

    Product <|-- ProductDetail : kế thừa
    Product ..> CatalogGroup : phân nhóm
    User "1" --> "0..*" Review : viết
    Product "1" --> "0..*" Review : nhận
    HomeSection "1" o-- "0..8" Product : chứa
    PagedResult "1" o-- "0..*" Product : chứa
    HomeSection ..> LightGCNModel : xếp hạng theo
    PagedResult ..> LightGCNModel : xếp hạng theo
```

*Hình 4.6: Biểu đồ lớp mức phân tích của hệ thống*

---

# CHƯƠNG 5
# THIẾT KẾ HỆ THỐNG

> **Mục tiêu thiết kế:** Chuyển hóa các mô hình phân tích ở Chương 4 thành bản thiết kế kỹ thuật chi tiết, định nghĩa rõ cấu trúc lớp, hợp đồng dữ liệu (API Contract), lược đồ cơ sở dữ liệu quan hệ, định dạng lưu trữ mô hình và kiến trúc triển khai nhằm đảm bảo hệ thống dễ mở rộng, dễ bảo trì và có thể triển khai song song giữa các thành phần.

---

## 5.1 Thiết kế lớp chi tiết

### 5.1.1 Nguyên tắc phân tầng kiến trúc ứng dụng

Để tránh phụ thuộc chéo giữa giao diện, logic nghiệp vụ, suy luận mô hình và truy vấn dữ liệu, hệ thống được thiết kế theo kiến trúc phân lớp rõ ràng:
1. **Tầng Trình bày (Presentation Layer):** Đảm nhận hiển thị giao diện, quản lý trạng thái phiên người dùng, gọi API và xử lý phản hồi.
2. **Tầng Điều tuyến API (Router / Controller Layer):** Tiếp nhận yêu cầu HTTP, kiểm tra hợp lệ tham số đầu vào, đóng gói dữ liệu đầu ra theo schema chuẩn hóa và ánh xạ mã lỗi HTTP.
3. **Tầng Nghiệp vụ (Service Layer):** Điều phối quy trình xử lý (gọi mô hình suy luận, kết hợp truy vấn kho dữ liệu, dựng cấu trúc trang chủ). Các hàm dựng/chọn phần hiển thị được thiết kế thuần túy (không thực hiện I/O) để thuận tiện kiểm thử đơn vị.
4. **Tầng Truy cập Dữ liệu (Repository Layer):** Đóng gói toàn bộ câu lệnh truy vấn SQL tham số hóa tới cơ sở dữ liệu, tách biệt hoàn toàn khỏi logic HTTP và logic mô hình.
5. **Tầng Lõi & Mô hình (Core & Model Layer):** Quản lý cấu hình môi trường, pool kết nối cơ sở dữ liệu, xử lý ngoại lệ chung và nạp/cache mô hình LightGCN.

### 5.1.2 Tinh chế thuộc tính, phương thức và hợp đồng dữ liệu

Bảng 5.1 đặc tả các lớp và module cốt lõi sau khi tinh chế kiểu dữ liệu, tham số và hành vi từ biểu đồ lớp phân tích.

*Bảng 5.1: Đặc tả chi tiết các lớp thiết kế của hệ thống*

| Thành phần | Tên lớp / Module | Thuộc tính / Cấu trúc dữ liệu chính | Phương thức / Trách nhiệm |
|---|---|---|---|
| **Mô hình ML** | `LightGCN` | `users: ndarray(U, D)`, `items: ndarray(I, D)`, `user_indices: dict[str, int]`, `parent_asins: list[str]`, `seen_items: ndarray`, `offsets: ndarray` | `__init__(directory)`: nạp và kiểm tra tính đồng bộ của bộ artifact.<br>`rank(user_id: str) -> list[str] \| None`: tính tích vô hướng, gán `-inf` cho mục thuộc tập train, sắp xếp giảm dần.<br>`seen_parent_asins(user_id: str) -> list[str]`: trả về danh sách mã sản phẩm đã tương tác trong tập train. |
| **Ngoại lệ ML** | `ModelUnavailable` | Kế thừa `RuntimeError` | Báo hiệu bộ artifact thiếu, sai kích thước hoặc chứa giá trị không hữu hạn (`NaN`/`Inf`). |
| **DTO Sản phẩm** | `ProductCard`, `ProductDetail`, `ProductPage` | `parent_asin: str`, `title: str`, `store: str \| None`, `average_rating: float`, `rating_number: int`, `price: Decimal \| None`, `image_url: str \| None`, các trường JSON chi tiết | Chuẩn hóa dữ liệu trả về qua hàm `present_product(row)`: ưu tiên chọn ảnh `MAIN` có URL HTTP(S) hợp lệ, thay tiêu đề rỗng bằng `parent_asin`. |
| **DTO Khuyến nghị & Trang chủ** | `RecommendationPage`, `HomeResponse`, `Section`, `DemoSettings`, `DemoUsers` | `items: list[ProductCard]`, `sections: list[Section]`, `strategy: str \| None`, `reason: str`, `has_more: bool`, `next_offset: int \| None` | Phân biệt rõ trạng thái `guest`, `known_user`, `unknown_user` và chiến lược `lightgcn`. |
| **Lớp Core** | `Settings`, `DBPool`, `ErrorHandler` | `database_url`, `cors_origins`, `demo_profile_enabled`, `artifacts_dir` | Quản lý cấu hình đọc từ biến môi trường, duy trì connection pool và chuyển đổi lỗi CSDL thành HTTP `503`. |
| **Nhóm Products** | `ProductsRouter`, `ProductsRepository` | Kết nối CSDL, tham số `q, category, group, page, page_size` | Truy vấn danh sách sản phẩm có lọc/tìm kiếm/phân trang, lấy danh sách `main_category` và chi tiết theo `parent_asin`. |
| **Nhóm Recommendations** | `RecommendationsRouter`, `RecommendationsService`, `RecommendationsRepository` | Đối tượng `LightGCN` cache theo tiến trình | Nạp mô hình một lần qua khóa đồng bộ, xếp hạng sản phẩm và cắt trang theo thứ tự model rồi ghép metadata. |
| **Nhóm Home** | `HomeRouter`, `HomeService`, `HomeRepository`, `HomeSections` | `ROW_SIZE = 8`, `GROUP_TITLES` | Thực thi truy vấn trong giao dịch chỉ đọc nhất quán (`REPEATABLE READ`), dựng hàng “Dành cho bạn” và các hàng danh mục. |

Biểu đồ lớp thiết kế chi tiết của hệ thống (tinh chế từ biểu đồ lớp phân tích ở Chương 4, bổ sung kiểu dữ liệu, lớp điều khiển, dịch vụ, kho dữ liệu và hợp đồng DTO) được minh họa tại Hình 5.1.

```mermaid
classDiagram
    class Settings {
        +str database_url
        +str cors_origins
        +bool demo_profile_enabled
        +str artifacts_dir
        +get_settings() Settings
        +recommendation_artifacts() Path
    }

    class DBPool {
        +create_pool(settings: Settings) ConnectionPool
        +get_db(request) Connection
    }

    class CatalogGroup {
        <<enumeration>>
        switch
        playstation
        xbox
        pc
        controllers
        headsets
        keyboard_mouse
        vr
        retro
    }

    class ProductCard {
        +str parent_asin
        +str title
        +str? store
        +str? main_category
        +float average_rating
        +int rating_number
        +Decimal? price
        +str? image_url
    }

    class ProductDetail {
        +list~str~ categories
        +list~str~ features
        +list~str~ description
        +list~dict~ images
        +dict details
    }

    class ProductPage {
        +list~ProductCard~ items
        +int page
        +int page_size
        +int total
        +int total_pages
    }

    class Section {
        +str id
        +str title
        +str kind
        +str description
        +str href
        +list~ProductCard~ items
    }

    class HomeResponse {
        +list~Section~ sections
        +str reason
    }

    class RecommendationPage {
        +list~ProductCard~ items
        +str? strategy
        +str reason
        +bool has_more
    }

    class DemoSettings {
        +bool enabled
    }

    class DemoUsers {
        +list~str~ users
        +int total
        +int? next_offset
    }

    class LightGCN {
        +ndarray users
        +ndarray items
        +dict~str, int~ user_indices
        +list~str~ parent_asins
        +ndarray seen_items
        +ndarray offsets
        +rank(user_id: str) list~str~?
        +seen_parent_asins(user_id: str) list~str~
    }

    class ModelUnavailable {
        <<exception>>
    }

    class ProductsRouter {
        +list_products(q, category, group, page, page_size) ProductPage
        +list_categories() list~str~
        +product_detail(parent_asin: str) ProductDetail
    }

    class ProductsRepository {
        +query_products(conn, q, category, group, page, page_size) tuple
        +query_categories(conn) list~str~
        +query_product_by_asin(conn, parent_asin: str) dict?
    }

    class AuthRouter {
        +demo_settings() DemoSettings
        +demo_users(offset: int) DemoUsers
    }

    class RecommendationsRouter {
        +list_recommendations(user_id, page, limit) RecommendationPage
    }

    class RecommendationsService {
        +get_model() LightGCN
        +recommend(conn, user_id: str?, limit: int, offset: int) dict
    }

    class RecommendationsRepository {
        +fetch_ranked(conn, ranked: list~str~, limit: int, offset: int) list~dict~
    }

    class HomeRouter {
        +get_home(user_id: str?) HomeResponse
    }

    class HomeService {
        +home_feed(conn, user_id: str?) dict
    }

    class HomeRepository {
        +fetch_candidates(conn, seen: list~str~, ranked: list~str~?) list~dict~
    }

    class HomeSections {
        +build_for_you(rows: list~dict~) dict?
        +build_category(rows: list~dict~, key: str) dict?
    }

    ProductCard <|-- ProductDetail
    ProductPage "1" o-- "0..*" ProductCard
    HomeResponse "1" *-- "0..*" Section
    Section "1" o-- "0..8" ProductCard
    RecommendationPage "1" o-- "0..*" ProductCard
    ProductsRouter ..> CatalogGroup

    ProductsRouter --> ProductsRepository
    ProductsRouter ..> ProductPage
    ProductsRouter ..> ProductDetail
    ProductsRepository --> DBPool

    RecommendationsRouter --> RecommendationsService
    AuthRouter ..> DemoSettings
    AuthRouter ..> DemoUsers
    RecommendationsRouter ..> RecommendationPage
    RecommendationsService --> RecommendationsRepository
    RecommendationsService --> LightGCN
    RecommendationsService ..> Settings
    RecommendationsRepository --> DBPool
    LightGCN ..> ModelUnavailable : throws

    HomeRouter --> HomeService
    HomeRouter ..> HomeResponse
    HomeService --> HomeRepository
    HomeService --> HomeSections
    HomeService --> RecommendationsService : get_model()
    HomeRepository --> DBPool
```

*Hình 5.1: Biểu đồ lớp thiết kế chi tiết của hệ thống*

### 5.1.3 Thiết kế giao diện lập trình ứng dụng (API Contract)

Toàn bộ giao tiếp giữa Frontend và Backend sử dụng giao thức HTTP/JSON theo chuẩn RESTful (phương thức `GET`), được thiết kế theo hợp đồng tại Bảng 5.2.

*Bảng 5.2: Đặc tả hợp đồng các điểm cuối API (API Endpoints)*

| Endpoint | Tham số đầu vào | Kết quả trả về (JSON) | Mã lỗi xử lý |
|---|---|---|---|
| `GET /api/products` | `q`, `category`, `group`, `page` ($\ge 1$), `page_size` ($1..100$) | `items`, `page`, `page_size`, `total`, `total_pages` | `422` (sai tham số), `503` (lỗi DB) |
| `GET /api/products/categories` | Không | Danh sách chuỗi `main_category` | `503` (lỗi DB) |
| `GET /api/products/{parent_asin}` | `parent_asin` (path) | Đối tượng `ProductDetail` | `404` (không thấy), `503` (lỗi DB) |
| `GET /api/auth/settings` | Không | `{ "enabled": boolean }` | — |
| `GET /api/auth/users` | `offset` ($\ge 0$) | `users` (tối đa 50 ID), `total`, `next_offset` | `403` (tính năng tắt), `503` (lỗi model) |
| `GET /api/home` | `user_id` (tùy chọn) | `sections` (tối đa 8 item/hàng), `reason` | `403` (tính năng tắt), `503` (lỗi DB/model) |
| `GET /api/recommendations` | `user_id`, `page` ($\ge 1$), `limit` ($1..50$) | `items`, `strategy`, `reason`, `has_more` | `403` (tính năng tắt), `422`, `503` |

---

## 5.2 Thiết kế cơ sở dữ liệu

Hệ thống lựa chọn kiến trúc lưu trữ hỗn hợp (Polyglot Persistence) phù hợp với đặc thù bài toán khuyến nghị:
- **Cơ sở dữ liệu quan hệ PostgreSQL:** Lưu trữ thông tin cấu trúc và bán cấu trúc (`JSONB`) của sản phẩm, người dùng và đánh giá, đảm bảo tính toàn vẹn tham chiếu và hỗ trợ lọc/phân trang hiệu quả.
- **Kho lưu trữ nhị phân và dạng cột (NumPy `.npy` & Apache Parquet):** Lưu trữ ma trận embedding và bảng ánh xạ của mô hình LightGCN trên đĩa, giúp nạp trực tiếp vào bộ nhớ (memory-mapped) để tính toán tích vô hướng với độ trễ thấp.

### 5.2.1 Mô hình quan hệ (ERD)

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
        text catalog_group "GENERATED STORED"
    }

    REVIEWS {
        bigint review_id PK "IDENTITY"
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

*Hình 5.2: Mô hình thực thể – quan hệ (ERD) của cơ sở dữ liệu PostgreSQL*

### 5.2.2 Đặc tả chi tiết các bảng dữ liệu

1. **Bảng `products`:** Lưu trữ metadata sản phẩm; sử dụng `parent_asin` làm khóa chính xuyên suốt giữa cơ sở dữ liệu, mô hình LightGCN và API. Cột `catalog_group` được thiết kế dạng cột sinh tự động (`GENERATED ALWAYS AS ... STORED`) để phân loại sản phẩm vào 9 nhóm hiển thị hoặc `NULL` (loại trừ sách, đĩa phim/nhạc, thẻ quà tặng) mà không làm biến đổi dữ liệu gốc.

*Bảng 5.3: Đặc tả cấu trúc bảng `products`*

| Tên cột | Kiểu PostgreSQL | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `parent_asin` | `TEXT` | `PRIMARY KEY`, `CHECK (length(trim(parent_asin)) > 0)` | Mã định danh sản phẩm cha duy nhất. |
| `title` | `TEXT` | `NOT NULL` | Tên sản phẩm. |
| `store` | `TEXT` | `NULL` | Tên cửa hàng hoặc nhà phát hành. |
| `main_category` | `TEXT` | `NULL` | Danh mục gốc từ dữ liệu nguồn. |
| `average_rating` | `NUMERIC(3,2)` | `NOT NULL`, `CHECK (average_rating BETWEEN 0 AND 5)` | Điểm đánh giá trung bình. |
| `rating_number` | `INTEGER` | `NOT NULL`, `CHECK (rating_number >= 0)` | Tổng số lượt đánh giá. |
| `price` | `NUMERIC` | `CHECK (price >= 0)` | Giá sản phẩm (có thể `NULL`). |
| `categories` | `JSONB` | `NOT NULL`, `CHECK (jsonb_typeof(categories) = 'array')` | Mảng phân cấp danh mục. |
| `features` | `JSONB` | `NOT NULL`, `CHECK (jsonb_typeof(features) = 'array')` | Mảng đặc điểm nổi bật. |
| `description` | `JSONB` | `NOT NULL`, `CHECK (jsonb_typeof(description) = 'array')` | Mảng mô tả chi tiết. |
| `images` | `JSONB` | `NOT NULL`, `CHECK (jsonb_typeof(images) = 'array')` | Mảng đối tượng ảnh đa độ phân giải. |
| `details` | `JSONB` | `NOT NULL`, `CHECK (jsonb_typeof(details) = 'object')` | Đối tượng thông số kỹ thuật. |
| `catalog_group` | `TEXT` | `GENERATED ALWAYS AS (...) STORED` | Nhóm hiển thị suy ra từ metadata. |

2. **Bảng `users`:** Quản lý danh sách định danh hồ sơ người dùng.

*Bảng 5.4: Đặc tả cấu trúc bảng `users`*

| Tên cột | Kiểu PostgreSQL | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `user_id` | `TEXT` | `PRIMARY KEY`, `CHECK (length(trim(user_id)) > 0)` | Mã định danh người dùng trong dữ liệu nguồn. |

3. **Bảng `reviews`:** Lưu trữ lịch sử đánh giá sản phẩm của người dùng. Trường `source_key` được thiết kế duy nhất (`UNIQUE`) nhằm hỗ trợ quá trình nhập dữ liệu có thể chạy lại an toàn (idempotent) mà không tạo bản ghi trùng lặp. Các khóa ngoại áp dụng `ON DELETE RESTRICT` để bảo vệ tính toàn vẹn lịch sử đánh giá.

*Bảng 5.5: Đặc tả cấu trúc bảng `reviews`*

| Tên cột | Kiểu PostgreSQL | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `review_id` | `BIGINT` | `GENERATED ALWAYS AS IDENTITY PRIMARY KEY` | Khóa chính nội bộ tự tăng. |
| `source_key` | `TEXT` | `NOT NULL`, `UNIQUE`, `CHECK (length(trim(source_key)) > 0)` | Khóa kỹ thuật nhận diện dòng dữ liệu nguồn. |
| `user_id` | `TEXT` | `NOT NULL`, `REFERENCES users(user_id) ON DELETE RESTRICT` | Khóa ngoại tham chiếu người viết đánh giá. |
| `parent_asin` | `TEXT` | `NOT NULL`, `REFERENCES products(parent_asin) ON DELETE RESTRICT` | Khóa ngoại tham chiếu sản phẩm. |
| `rating` | `NUMERIC(3,2)` | `NOT NULL`, `CHECK (rating BETWEEN 1 AND 5)` | Điểm đánh giá (1–5 sao). |
| `title` | `TEXT` | `NULL` | Tiêu đề đánh giá. |
| `text` | `TEXT` | `NULL` | Nội dung đánh giá. |
| `reviewed_at` | `TIMESTAMPTZ` | `NOT NULL` | Thời điểm đánh giá (múi giờ UTC). |
| `helpful_vote` | `INTEGER` | `NOT NULL`, `CHECK (helpful_vote >= 0)` | Số lượt bình chọn hữu ích. |
| `verified_purchase` | `BOOLEAN` | `NOT NULL` | Xác nhận giao dịch mua hàng hợp lệ. |

### 5.2.3 Thiết kế chỉ mục và cấu trúc lưu trữ mô hình LightGCN

- **Chỉ mục PostgreSQL:**
  - `products_catalog_group_idx ON products (catalog_group, parent_asin)`: tối ưu truy vấn lọc theo nhóm và phân trang ổn định.
  - `reviews_product_time_idx ON reviews (parent_asin, reviewed_at DESC, review_id DESC)`: tối ưu truy xuất đánh giá mới nhất theo sản phẩm.
  - `reviews_user_time_idx ON reviews (user_id, reviewed_at DESC, review_id DESC)`: tối ưu truy xuất lịch sử đánh giá theo người dùng.

- **Bộ artifact mô hình LightGCN:** Được quản lý như một gói đồng bộ phiên bản (Bảng 5.6), liên kết logic với PostgreSQL thông qua `user_id` và `parent_asin`.

*Bảng 5.6: Đặc tả cấu trúc lưu trữ artifact mô hình LightGCN*

| Tên tệp | Định dạng | Cấu trúc dữ liệu | Vai trò thiết kế |
|---|---|---|---|
| `config.json` | JSON | Siêu tham số (`model_name`, `n_users`, `n_items`, `embedding_dim`, `n_layers`) và chỉ số đánh giá | Đối chiếu tính hợp lệ về kích thước khi nạp mô hình. |
| `user_emb.npy` | NumPy Binary | Ma trận số thực kích thước $U \times D$ ($94.762 \times 128$) | Biểu diễn embedding người dùng. |
| `item_emb.npy` | NumPy Binary | Ma trận số thực kích thước $I \times D$ ($25.527 \times 128$) | Biểu diễn embedding sản phẩm. |
| `user_mapping.parquet` | Apache Parquet | Bảng 2 cột (`user_idx`, `user_id`) | Ánh xạ tường minh giữa chỉ số ma trận và định danh người dùng. |
| `item_mapping.parquet` | Apache Parquet | Bảng 2 cột (`item_idx`, `parent_asin`) | Ánh xạ tường minh giữa chỉ số ma trận và mã sản phẩm. |
| `train_interactions.parquet` | Apache Parquet | Bảng 2 cột (`user_idx`, `item_idx`) | Tập tương tác huấn luyện dùng để loại trừ sản phẩm đã thấy khi gợi ý. |

---

## 5.3 Thiết kế kiến trúc triển khai

### 5.3.1 Biểu đồ thành phần (Component Diagram)

Hệ thống được tổ chức thành các thành phần phần mềm độc lập, giao tiếp thông qua các giao diện (interface) rõ ràng như minh họa tại Hình 5.3.

```mermaid
flowchart TB
    subgraph ClientApp ["Thành phần Giao diện Web (SPA)"]
        Shell["App Shell & Routing"]
        ProfileMgr["Quản lý Hồ sơ Demo"]
        CatalogUI["Giao diện Catalog & Chi tiết"]
        RecUI["Giao diện Khuyến nghị"]
        Shell --> ProfileMgr
        Shell --> CatalogUI
        Shell --> RecUI
    end

    subgraph APIServer ["Thành phần Máy chủ Ứng dụng (REST API)"]
        CoreComp["Core Infrastructure<br/>(Config, DB Pool, Error Handler)"]
        ProdComp["Products Component"]
        HomeComp["Home Orchestration Component"]
        RecComp["Recommendations Component"]

        HomeComp --> RecComp
        ProdComp --> CoreComp
        HomeComp --> CoreComp
        RecComp --> CoreComp
    end

    subgraph Inference ["Thành phần Suy luận Mô hình"]
        LightGCNComp["LightGCN Inference Engine"]
        ArtifactStore[("Kho Artifact<br/>(.npy, .parquet, .json)")]
        LightGCNComp --> ArtifactStore
    end

    subgraph Database ["Thành phần Lưu trữ Dữ liệu"]
        PGDB[("PostgreSQL Database<br/>(products, users, reviews)")]
    end

    CatalogUI -->|"REST GET /api/products*"| ProdComp
    ProfileMgr -->|"REST GET /api/recommendations/demo-*"| RecComp
    RecUI -->|"REST GET /api/recommendations*"| RecComp
    RecUI -->|"REST GET /api/home"| HomeComp
    RecComp --> LightGCNComp
    ProdComp -->|"SQL Pool"| PGDB
    HomeComp -->|"SQL Pool"| PGDB
    RecComp -->|"SQL Pool"| PGDB
```

*Hình 5.3: Biểu đồ thành phần (Component Diagram) của hệ thống*

### 5.3.2 Biểu đồ triển khai (Deployment Diagram)

Mô hình triển khai vật lý của hệ thống được thiết kế theo kiến trúc Client – Server kết hợp container hóa cơ sở dữ liệu (Hình 5.4), đảm bảo dễ dàng thiết lập môi trường phát triển cục bộ cũng như mở rộng lên môi trường vận hành thực tế:
- **Client Node (Trình duyệt Web):** Thực thi ứng dụng giao diện một trang (SPA), lưu trữ trạng thái hồ sơ phiên làm việc và tùy chọn giao diện người dùng cục bộ.
- **Web / Proxy Node:** Phục vụ tài nguyên tĩnh hoặc đóng vai trò reverse proxy định tuyến các yêu cầu `/api/*` về máy chủ ứng dụng Backend.
- **Application Server Node:** Thực thi ứng dụng Backend đa luồng, duy trì pool kết nối tới cơ sở dữ liệu và giữ mô hình LightGCN trong bộ nhớ tiến trình (nạp trực tiếp từ ổ đĩa cục bộ qua cơ chế ánh xạ bộ nhớ `mmap`).
- **Database Container Node:** Đóng gói hệ quản trị cơ sở dữ liệu PostgreSQL 17 trong container độc lập (Docker), gắn phân vùng lưu trữ bền vững (*volume*) và kịch bản khởi tạo lược đồ tự động.

```mermaid
flowchart LR
    subgraph ClientNode ["<<device>> Máy khách (Trình duyệt Web)"]
        SPA["Ứng dụng Web SPA<br/>(Session & Local Storage)"]
    end

    subgraph ServerNode ["<<server>> Máy chủ Ứng dụng"]
        subgraph WebNode ["<<executionEnvironment>> Web Server / Reverse Proxy (:5173)"]
            Proxy["Static Host & Proxy (/api -> :8000)"]
        end

        subgraph AppNode ["<<executionEnvironment>> Backend ASGI Server (:8000)"]
            API["API Service"]
            ModelMem["LightGCN Model Cache (RAM)"]
            Pool["Database Connection Pool"]
            API --> ModelMem
            API --> Pool
        end

        LocalDisk[("Ổ đĩa cục bộ<br/>Thư mục Artifact LightGCN")]
        ModelMem -->|"Đọc & mmap"| LocalDisk

        subgraph DBContainer ["<<container>> Docker Container: PostgreSQL 17 (:5432)"]
            PGEngine["PostgreSQL Engine"]
            DataVol[("Persistent Volume<br/>& Schema Init")]
            PGEngine --- DataVol
        end
    end

    SPA <-->|"HTTP / JSON"| Proxy
    Proxy <-->|"HTTP / JSON"| API
    Pool <-->|"TCP/IP (PostgreSQL Protocol)"| PGEngine
```

*Hình 5.4: Biểu đồ triển khai (Deployment Diagram) của hệ thống*
