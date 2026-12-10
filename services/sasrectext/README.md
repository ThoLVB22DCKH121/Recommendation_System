# Thành phần demo SASRecText + BLaIR

Phần bàn giao riêng của SASRecText. Không sửa service LightGCN, adapter GRU,
backend chung hay giao diện của nhóm. Thành viên phụ trách tích hợp sẽ chọn
cách gọi adapter hoặc API này khi ghép lên `main`.

## Chạy riêng trong repo

Yêu cầu Python >= 3.11. Từ gốc repo, trong môi trường Python đang sử dụng:

```powershell
python -m pip install -e './services/sasrectext'
python -m uvicorn sasrectext_demo.api:app --host 127.0.0.1 --port 8002
```

Mở `http://127.0.0.1:8002/docs`. Cổng 8002 và namespace `/v1/sasrectext`
được tách khỏi cổng và route của các mô hình khác; có thể đổi cổng khi chạy.
Không tự đọc hay ghi đè `.env` của backend hoặc service khuyến nghị hiện có.
Hai biến `SASRECTEXT_ARTIFACTS` và `SASRECTEXT_HISTORY_SCOPE` là tùy chọn,
tham khảo `.env.example`; file ví dụ không tự được nạp.

## Các file bắt buộc đã kèm trên nhánh

Tại `ml/artifacts/sasrectext/`:

- `best.pt`: trọng số epoch 38, bảng E BLaIR và ánh xạ ASIN trong checkpoint.
- `histories.json`: lịch sử train khớp checkpoint.
- `observed_histories.json`: lịch sử đã quan sát đầy đủ cho demo bước kế tiếp.
- `artifact_manifest.json`: kích thước và SHA-256 để đối chiếu bộ bàn giao.

Không cần train lại, tải bộ mã hóa BLaIR hay mã hóa lại văn bản. Thành phần
nạp CPU một lần; mỗi yêu cầu tính ngữ cảnh SASRecText từ lịch sử rồi xếp hạng.

## Điểm nối cho người tích hợp

Có thể dùng Python trực tiếp trong tiến trình dịch vụ chung:

```python
from pathlib import Path
from sasrectext_demo import SASRecTextRanker

sas = SASRecTextRanker(Path('ml/artifacts/sasrectext'), history_scope='all_observed')
ranked_asins = sas.rank(user_id)  # toàn bộ thứ tự; None nếu hồ sơ không có
top20 = sas.recommend(user_id, k=20)  # ASIN, rank, score và metadata checkpoint
```

Giữ một instance trong bộ nhớ, không khởi tạo lại cho từng yêu cầu. Adapter
chỉ dùng mapping của SASRecText; ghép với catalog chung bằng `parent_asin`,
không dùng ID nội bộ hay embedding của LightGCN/GRU. Backend nhóm tiếp tục
lấy tên/ảnh từ catalog thật và giữ thứ tự ASIN nhận được. Checkpoint không
chứa toàn bộ ảnh hoặc cơ sở dữ liệu catalog của web.

API tương ứng khi chạy riêng:

| Route | Kết quả |
| --- | --- |
| `GET /v1/sasrectext/health` | Nạp thật và báo số hồ sơ/ứng viên |
| `GET /v1/sasrectext/ranking?user_id=...` | `parent_asins` và `strategy=sasrectext` |
| `GET /v1/sasrectext/recommendations?user_id=...&k=20` | Top-10/20, hạng và điểm thật |
| `GET /v1/sasrectext/users?offset=0` | Phân trang hồ sơ riêng của mô hình |
| `GET /v1/sasrectext/history?user_id=...` | Đủ lịch sử, mới nhất số 1; ngữ cảnh tách riêng |

Có thể `include_router(sasrectext_demo.api.router)` vào app chung thay vì chạy
dịch vụ riêng. Khi đó app chung cần ánh xạ `SASRecTextUnavailable` thành 503
như ví dụ trong `api.py`. Không tự fallback sang mô hình khác khi SASRecText lỗi.
Việc định tuyến lựa chọn mô hình và ghép giao diện do người tích hợp `main` làm.

## Phạm vi và giao thức

- K=10/20; loại PAD; giữ ứng viên đã có trong lịch sử; hòa điểm theo ID tăng dần.
- Hiển thị toàn bộ lịch sử; đầu vào model chỉ lấy tối đa 50 ASIN hợp lệ gần nhất.
- `all_observed` coi các tương tác nguồn đã biết là quá khứ cho demo bước tiếp theo.
  Không dùng lịch sử này để chấm lại target held-out cũ hoặc sửa metric báo cáo.
- Không cập nhật trọng số khi gọi API; không hỗ trợ item ngoài danh mục checkpoint.
- Điểm xếp hạng không phải xác suất đã hiệu chỉnh. Không mặc định so sánh chất
  lượng với LightGCN/GRU nếu tập mẫu hoặc chính sách loại lịch sử khác nhau.

## Kiểm thử thành phần

```powershell
python -m pip install -e './services/sasrectext[dev]'
python -m pytest services/sasrectext/tests -q
```

Các kiểm thử dùng checkpoint nhỏ trong thư mục tạm, kiểm tra thứ tự, tính toàn
vẹn mapping, giới hạn ngữ cảnh, lịch sử đầy đủ và việc cùng tồn tại route khác.
