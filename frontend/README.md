# Frontend GameShelf

Chạy `npm.cmd ci`, `npm.cmd run dev` trong thư mục này. Vite dùng API backend hiện có qua proxy `/api` trên cổng 8000.

## Luồng trải nghiệm

- Khách xem các hàng danh mục; chọn hồ sơ demo để xem khuyến nghị theo đúng thứ tự model.
- Trang khám phá có tìm kiếm, lọc nhóm và phân trang. Không sắp xếp riêng một trang rồi trình bày như toàn bộ catalog.
- Thẻ và chi tiết sản phẩm có nút yêu thích, thêm vào giỏ. Sản phẩm thiếu giá không thêm vào giỏ được.
- Trang chi tiết đọc review thật qua `/api/products/{parent_asin}/reviews`, lọc số sao và phân trang 5 nhận xét/lần; chưa hỗ trợ gửi review.
- `/favorites`: danh sách đã lưu.
- `/cart`: tăng/giảm số lượng, xóa sản phẩm, tổng tiền USD.
- `/checkout`: điền thông tin giả, xác nhận mô phỏng rồi tạo đơn. Không yêu cầu thẻ, không thu tiền, không gọi backend đặt hàng.
- `/orders/:orderId`: xem đơn đã tạo; `/account`: hồ sơ và lịch sử đơn.

## Dữ liệu mô phỏng

`ShopProvider` lưu giỏ, yêu thích và đơn vào localStorage với khóa `gameshelf-shop-v1:<user_id>`; khách dùng khóa `guest`. Đổi hồ sơ chuyển kho dữ liệu, không tự chuyển giỏ của khách sang tài khoản. Địa chỉ chi tiết chỉ nằm trong form và không được lưu vào đơn. Đơn lưu tên, tỉnh/thành và snapshot sản phẩm/giá tại lúc xác nhận.

Dữ liệu chỉ tồn tại trên trình duyệt này; xóa dữ liệu trình duyệt sẽ mất lịch sử. Nếu localStorage bị chặn hoặc hết dung lượng, giao diện báo dữ liệu chỉ còn trong phiên. Các thao tác mô phỏng không cập nhật mô hình hay PostgreSQL.

## Kiểm thử

`npm.cmd run build` kiểm tra TypeScript và tạo bản build. `npm.cmd test` chạy Playwright bằng Chrome, dùng API giả lập. `tests/shop.spec.ts` kiểm tra tiền, giỏ hàng, đơn, lưu dữ liệu, phân tách hồ sơ và bố cục mobile. Kiểm tra API thật riêng khi chạy toàn hệ thống.
