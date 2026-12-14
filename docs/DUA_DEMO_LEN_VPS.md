# Đưa bản demo khuyến nghị lên Internet

Chọn mục 1 để gửi link cho thầy xem ngay. Chọn mục 2 đến 5 nếu muốn website hoạt động cả khi tắt laptop.

**Trước khi chia sẻ**, hãy kiểm tra phạm vi dữ liệu muốn công khai. Ai mở được trang cũng có thể chọn hồ sơ Amazon, xem mã người dùng, lịch sử tương tác và đánh giá. Tính năng chọn hồ sơ chỉ phục vụ demo.

## 1. Chia sẻ tạm thời từ Windows

Kiểm tra [trang đăng nhập](http://127.0.0.1:8080/login). Nếu trang chưa chạy, làm theo [README](../README.md#chạy-thử-bản-production-trên-máy).
Cài [cloudflared](https://developers.cloudflare.com/tunnel/downloads/) một lần trong PowerShell.

```powershell
winget install --id Cloudflare.cloudflared --exact
```

Mở PowerShell mới và chạy

```powershell
cloudflared tunnel --url http://127.0.0.1:8080
```

Mở đường dẫn HTTPS có đuôi `trycloudflare.com` trên điện thoại dùng 4G/5G rồi gửi link.
Giữ máy, Docker và cửa sổ PowerShell hoạt động. Nhấn `Ctrl+C` để ngừng chia sẻ.
[Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) tạo link tạm thời, không cần tên miền.

## 2. Chuẩn bị VPS cho bản chạy lâu dài

Ví dụ dưới đây dùng VPS Ubuntu x86-64 mới, tài khoản SSH có quyền sudo và tên miền riêng.
Thay `deploy@IP_VPS` và `demo.example.com` bằng thông tin của bạn.

- Cài [Docker Engine và Compose plugin](https://docs.docker.com/engine/install/ubuntu/). Dùng Compose hỗ trợ [!reset và !override](https://docs.docker.com/reference/compose-file/merge/).
- Trỏ bản ghi DNS loại A của `demo.example.com` về IPv4 của VPS. Cho phép TCP 80 và 443 cho web, giới hạn SSH cho người quản trị. Giữ 8080, 8000, 8001 và 5432 ở nội bộ.
- Kiểm tra dung lượng trống cho Docker, PostgreSQL khi giải nén, chỉ mục và bản sao lưu. Giữ bản sao lưu ngoài thư mục Git và ngoài thư mục web.

## 3. Chuyển mã nguồn, mô hình và dữ liệu từ Windows

Chạy tại thư mục gốc dự án trong PowerShell khi PostgreSQL đang hoạt động.
Các lệnh dưới đây đọc nội dung hiện tại trên máy, gồm cả cấu hình production chưa commit.

```powershell
$server = 'deploy@IP_VPS'
$out = Join-Path $HOME ('gameshelf-' + (Get-Date -Format yyyyMMdd-HHmmss))
New-Item -ItemType Directory -Path $out
$files = git ls-files -- backend frontend services/recommendation
$files += 'compose.yaml','compose.prod.yaml','frontend/Dockerfile','frontend/.dockerignore','frontend/nginx.conf'
$files += Get-Content compose.prod.yaml | ForEach-Object {
    if ($_ -match '^\s+- \./(ml/artifacts/[^:]+):') { $Matches[1] }
}
$files = $files | Sort-Object -Unique
if ($files -match '(^|/)\.env$') { throw 'Kiểm tra lại danh sách vì có tệp .env' }
tar.exe -czf "$out/app.tar.gz" @files
if ($LASTEXITCODE) { throw 'Đóng gói ứng dụng thất bại' }
```

Xuất riêng dữ liệu vì Compose đã tạo bảng bằng `backend/schema.sql` khi khởi tạo volume mới.
Dùng [pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html) và `docker compose cp` để giữ nguyên tệp nhị phân trên Windows.

```powershell
$prod = @('--env-file','backend/.env','-f','compose.yaml','-f','compose.prod.yaml')
docker compose @prod exec -T db sh -c 'pg_dump -U $POSTGRES_USER -d $POSTGRES_DB -Fc --data-only --no-owner --no-acl -f /tmp/gameshelf.dump'
if ($LASTEXITCODE) { throw 'Xuất dữ liệu thất bại' }
docker compose @prod cp db:/tmp/gameshelf.dump "$out/gameshelf.dump"
if ($LASTEXITCODE) { throw 'Sao chép dữ liệu thất bại' }
ssh $server 'mkdir -m 700 ~/gameshelf-release'
if ($LASTEXITCODE) { throw 'Kiểm tra SSH hoặc thư mục đích đã tồn tại' }
scp "$out/app.tar.gz" "$out/gameshelf.dump" "${server}:gameshelf-release/"
```

Kiểm tra `scp` thành công trước khi tiếp tục. Không đưa tệp dump lên GitHub.

## 4. Khôi phục trên VPS mới

Chạy `ssh $server` từ PowerShell. Các lệnh tiếp theo dùng Bash trên VPS mới, trong cùng phiên SSH.
Nếu đã có thư mục `~/gameshelf`, dừng lại để kiểm tra bản đang chạy trước khi giải nén.

```bash
mkdir -m 700 ~/gameshelf && cd ~/gameshelf && tar -xzf ~/gameshelf-release/app.tar.gz
set -o noclobber
umask 077
echo "POSTGRES_PASSWORD=$(openssl rand -hex 32)" > backend/.env
prod=(sudo docker compose --env-file backend/.env -f compose.yaml -f compose.prod.yaml)
"${prod[@]}" config --quiet
"${prod[@]}" up -d --wait db
"${prod[@]}" exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT EXISTS(SELECT FROM products) OR EXISTS(SELECT FROM users) OR EXISTS(SELECT FROM reviews) AS has_data"'
```

**Chỉ tiếp tục khi `has_data` trả về `f`**. Nếu đã có dữ liệu, dừng lại và kiểm tra volume đang dùng. Không tạo lại mật khẩu trên hệ thống đã triển khai.

```bash
"${prod[@]}" cp ~/gameshelf-release/gameshelf.dump db:/tmp/gameshelf.dump
"${prod[@]}" exec -T db sh -c 'pg_restore --single-transaction --data-only --no-owner --no-acl -U "$POSTGRES_USER" -d "$POSTGRES_DB" /tmp/gameshelf.dump'
```

Chờ [pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html) kết thúc thành công rồi chạy

```bash
"${prod[@]}" exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "ANALYZE"'
"${prod[@]}" up -d --build --wait
"${prod[@]}" ps
curl -fsS 'http://127.0.0.1:8080/api/products?page_size=1'
```

Kiểm tra cả bốn container đều `healthy` và `total` khớp catalog gốc. Bản hiện tại có 25.612 sản phẩm.
Nếu có lỗi, xem `"${prod[@]}" logs --tail 60` và kiểm tra dung lượng đĩa. Tránh `down -v` vì tùy chọn này xóa volume.

## 5. Bật HTTPS và kiểm tra từ bên ngoài

Cài [Caddy trên Ubuntu](https://caddyserver.com/docs/install#debian-ubuntu-raspbian) trên máy chủ.
Mở `sudoedit /etc/caddy/Caddyfile`. Trên VPS mới, thay khối website mặc định bằng cấu hình sau.

```caddyfile
demo.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
curl -fsS -o /dev/null -w '%{http_code}\n' https://demo.example.com/login
```

[Caddy tự xin chứng chỉ HTTPS](https://caddyserver.com/docs/quick-starts/reverse-proxy/) khi DNS và các cổng đã sẵn sàng.
Nếu nhận HTTP 200, thử chọn hồ sơ trên điện thoại, đổi cả ba mô hình, mở lịch sử rồi xem chi tiết và đánh giá.
Nginx phía sau Caddy có thể thấy chung IP của proxy. Trước khi demo đông người, kiểm tra lỗi 429 và chuyển giới hạn theo IP ra proxy ngoài nếu cần.

Các lần cập nhật ứng dụng sau chỉ cần thay mã nguồn và bộ mô hình tương ứng rồi chạy lại Compose với `up -d --build --wait`. Giữ nguyên `backend/.env` và volume, bỏ qua bước nhập lại dữ liệu.
