# GameShelf · Hệ khuyến nghị sản phẩm

Bản web nhóm dùng React/TypeScript, FastAPI và PostgreSQL. Hiện tích hợp **LightGCN**
và **GRU4Rec-style** trên cùng 25.527 sản phẩm và 94.762 người dùng Video_Games 5-core.

## Mở bản đã chuẩn bị trên máy này

1. Mở Docker Desktop và chờ Docker sẵn sàng.
2. Nhấp đúp **MO_WEB_NHOM.command**.
3. Trình duyệt mở **http://127.0.0.1:8001** khi dữ liệu đã sẵn sàng.
4. Qua biểu tượng **Tài khoản**, chọn một hồ sơ demo.
5. Ở khối khuyến nghị trang chủ, chọn **LightGCN** hoặc **GRU4Rec-style** và số gợi ý, tối đa 20 trên giao diện.
6. Mở trang **Mô hình** để xem kết quả test GRU, gồm Recall@20 và NDCG@20.

Giữ Terminal mở khi sử dụng; nhấn Control + C để dừng server. Có thể chạy
`./MO_WEB_NHOM.command --no-browser` nếu không muốn tự mở trình duyệt.

Bộ mở local dùng container PostgreSQL 17 riêng, chỉ gắn cổng 127.0.0.1:55432.
Dữ liệu nằm trong named volume riêng của dự án. Mật khẩu ngẫu nhiên được giữ trong
.runtime, không đưa lên Git. Không thay đổi cơ sở dữ liệu hoặc container của dự án khác.
Metadata nguồn thật đã được nhập đủ 25.527 sản phẩm vào bản local.

## Chức năng

- Tìm kiếm, lọc danh mục, phân trang và xem chi tiết sản phẩm.
- Banner sản phẩm và giao diện sáng/tối, hỗ trợ màn hình nhỏ.
- Chọn và đổi hồ sơ demo, tự cập nhật gợi ý theo mô hình được chọn.
- Chọn 1, 5, 8, 10 hoặc 20 kết quả; lựa chọn mô hình giữ trong sessionStorage.
- Khách chưa có hồ sơ nhận sản phẩm Video Games được đánh giá nhiều trong metadata.
- Hồ sơ demo từ dữ liệu Amazon, chưa phải tài khoản đăng nhập xác thực.

## GRU được tích hợp như thế nào?

Checkpoint GRU: **base, seed 42, epoch 6**, đã chọn bằng validation trong notebook 04.
Lịch sử phục vụ web được xuất từ **train.parquet**, lấy prefix cuối của từng người dùng,
append target cuối đã quan sát trong train rồi giữ tối đa 50 tương tác gần nhất.
Validation/test không được dùng để tạo lịch sử phục vụ web.

GRU và LightGCN có mapping riêng; kết quả được ghép bằng parent_asin với catalog chung.
GRU dùng ID 1..N và padding 0; LightGCN dùng chỉ số 0..N-1. Không tráo hai mapping.

LightGCN loại sản phẩm đã tương tác trong train. GRU giữ các sản phẩm đó trong tập ứng viên
để khớp với thí nghiệm GRU đã chốt. Các chế độ được giải thích trên giao diện;
cần thống nhất giao thức đánh giá trước khi kết luận mô hình nào tốt hơn.
Điểm mô hình không phải xác suất mua hàng. Dữ liệu là lịch sử review, không phải giỏ hàng.

## Kết quả GRU đã kiểm lại

94.262 mẫu test, full ranking 25.527 sản phẩm. Trung bình ba seed 42, 7 và 2026:

| Chỉ số | Giá trị |
|---|---:|
| Recall@1 | 1,3788% |
| Recall@10 | 7,9505% |
| NDCG@10 | 0,041174 |
| Recall@20 | **12,2510%** |
| NDCG@20 | **0,051986** |

@20 được tính từ thứ hạng target đã lưu. Không huấn luyện lại hoặc chọn lại checkpoint.
Baseline trong bảng thực nghiệm là tần suất train; phần khám phá cho khách trên web
xếp theo số lượt đánh giá trong metadata. Đây là hai mục đích khác nhau.

## Chạy bằng môi trường của nhóm

Python, Node.js, Docker Desktop. Chạy tại thư mục gốc dự án (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
```

Trong .env đặt POSTGRES_PASSWORD riêng và bật RECOMMENDATION_DEMO_ENABLED=true
cho demo local. Sau đó:

```powershell
docker compose up -d --wait db
.\.venv\Scripts\python -m backend.import_products ml/metadata/meta_Video_Games.jsonl.gz --mapping ml/artifacts/gru4rec/item_mapping.json --skip-invalid
.\.venv\Scripts\python -m uvicorn backend.app.main:app --env-file .env --port 8000
```

Terminal khác:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Mở http://127.0.0.1:5173; API docs ở http://127.0.0.1:8000/docs.
Trên macOS/Linux dùng .venv/bin/python thay cho đường dẫn Scripts của Windows.

Metadata lớn không được lưu trên Git. Nguồn chính thức:
[Amazon Reviews 2023 — Video Games metadata](https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/meta_categories/meta_Video_Games.jsonl.gz).
Công cụ nhập hỗ trợ JSONL và JSONL.GZ, có --dry-run, lọc mapping và thống kê bản ghi lỗi.
Bản ghi lỗi được bỏ qua chỉ khi chỉ định --skip-invalid; dữ liệu giả không được tự điền vào rating.

## Mã nguồn chính

- backend/app/recommendations/gru.py: kiến trúc GRU, kiểm bộ artifact, suy luận train-history.
- backend/app/recommendations/service.py: chọn adapter, join metadata và xử lý khách mới.
- backend/app/recommendations/router.py: API model, gợi ý và báo cáo chỉ số GRU.
- backend/import_products.py: công cụ nhập metadata đã được khôi phục.
- frontend/src/products/Recommendations.tsx: chọn model và số gợi ý.
- frontend/src/products/ModelPage.tsx: bảng chỉ số và giải thích giao thức.
- ml/artifacts/gru4rec: checkpoint, mapping, lịch sử train và kết quả đã kiểm lại.
- ml/scripts/export_gru.py: xuất lại bộ GRU từ thư mục đồ án, không đọc validation/test cho lịch sử.

Đọc [ghi chú tích hợp](docs/TICH_HOP_GRU.md) để hiểu thay đổi và giới hạn so sánh.

## Kiểm tra

```powershell
.\.venv\Scripts\python -m pip install -r backend/requirements-dev.txt
.\.venv\Scripts\python -m unittest discover -s tests -v
cd frontend
npm.cmd run build
npm.cmd test
```

TEST_DATABASE_URL cần được đặt để chạy các kiểm tra PostgreSQL bằng bảng tạm.
Đợt kiểm tra local này: **27 kiểm tra backend đạt, không bỏ qua kiểm tra DB**;
build frontend đạt; API thật của cả hai model trả đúng 20 sản phẩm.
Thứ hạng GRU đối chiếu đúng với ba ví dụ notebook 05 và cùng lịch sử train trên API thật.

Bộ 12 E2E đã được gọi nhưng Chrome tự động không khởi động được trong môi trường
kiểm tra (SIGABRT/EPERM). Không tính đây là 12 kiểm tra đã đạt. Trang dữ liệu thật và
bảng @20 đã được kiểm tra qua trình duyệt tích hợp.

## Trạng thái Git

Bản tích hợp dựa trên main tại commit b01fef7c486aade0f0db59c456cadcb0b72c1619,
được tách trên nhánh **feat/gru4rec-top20** để review trước khi gộp vào main.
Tệp metadata lớn, môi trường cài đặt, cache, mật khẩu và dữ liệu runtime được loại khỏi Git.
