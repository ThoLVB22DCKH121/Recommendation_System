# Ghi chú tích hợp GRU vào web nhóm

Bản này giữ giao diện GameShelf và adapter LightGCN của repo gốc. GRU được bổ sung
qua tham số model=gru4rec của GET /api/recommendations; mặc định vẫn là LightGCN.
Chọn profile demo như trước, sau đó đổi model trong khối khuyến nghị ở trang chủ.

## Đầu vào và đầu ra

- UI gửi user_id, model và limit. Profile demo được bật riêng cho local.
- LightGCN dùng embedding của user và loại train-seen items.
- GRU tra chuỗi train có thứ tự, lấy tối đa 50 ID gần nhất và chấm điểm 25.527 ứng viên.
- Kết quả trả cùng ProductCard: parent_asin, tên, ảnh, thông tin đánh giá từ metadata thật.
- strategy cho biết lightgcn, gru4rec hay popular; reason phân biệt known_user, unknown_user, guest.
- GRU trả thêm history_length và seen_policy=keep_seen. Không gọi kết quả fallback là kết quả GRU.

## Mapping và nguồn lịch sử

Hai bộ đã được kiểm tra có cùng 25.527 ASIN và 94.762 user ID nhưng khác cách đánh số.
Giữ nguyên embedding/checkpoint và mapping của từng mô hình. Hệ thống chỉ nối qua ASIN.
train_histories.parquet do ml/scripts/export_gru.py tạo từ train.parquet; không dùng
val_interactions.parquet, test_interactions.parquet hoặc các target đã giữ lại cho test.
Checkpoint và ba tệp bắt buộc được kiểm SHA-256 trước khi nạp model.

## Báo cáo @20

GET /api/recommendations/gru-metrics đọc CSV đã kiểm lại và xác thực hash của CSV.
Dữ liệu chứa baseline và ba seed GRU; bảng tổng hợp dùng mean/std giữa ba seed,
std theo ddof=1. Trang Mô hình hiển thị Recall@1, Recall@10, NDCG@10, Recall@20 và NDCG@20.
Báo cáo này là đánh giá offline đã chốt, không phải điểm chất lượng đo từ một lần demo.

## Các điểm đã sửa khi rà soát repo

1. Khôi phục backend/import_products.py, gồm kiểm trường dữ liệu, giá thiếu giữ NULL,
   nhập streaming và rollback toàn bộ nếu một dòng sau lỗi trong chế độ strict.
2. Thêm adapter GRU và xác minh cohort/mapping; lịch sử phục vụ chỉ từ train.
3. Giữ adapter LightGCN và các bộ artifact gốc của thành viên khác.
4. Thêm model selector, lựa chọn 20 kết quả và trang chỉ số.
5. Thêm chế độ phục vụ frontend build bằng FastAPI để mở local bằng một tệp command.
6. Thêm bộ mở local dùng PostgreSQL Docker riêng; không dùng cơ sở dữ liệu của dự án khác.

LightGCN và GRU đang khác chính sách lọc ứng viên đã thấy. Các số trong config LightGCN
chưa được kiểm lại theo giao thức GRU, vì vậy chưa đưa hai bảng vào so sánh trực tiếp.
Khi thêm model thứ ba, cần thống nhất tập chia, tập ứng viên, masking và cách tính chỉ số.

## Kiểm chứng đã thực hiện

- 27 kiểm tra backend với PostgreSQL thật: đạt.
- Build TypeScript/Vite: đạt.
- Hai API model trả 20 sản phẩm thật cho cùng một hồ sơ: đạt.
- GRU trên web giữ đúng thứ hạng của implementation gốc với cùng lịch sử: đạt.
- Ba ví dụ notebook 05: thứ hạng giữ nguyên.
- Recall@20/NDCG@20 được xác nhận trên trang web và API.
- 12 E2E chưa chạy được phần thân do Chrome tự động bị môi trường chặn khi khởi động.

Các thay đổi được tách trên nhánh feat/gru4rec-top20; cần review trước khi gộp vào main.
Bộ Web riêng vẫn được giữ ở máy để đối chiếu.
