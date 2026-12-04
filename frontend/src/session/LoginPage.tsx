import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Gamepad2 } from 'lucide-react';
import { useDemoProfile } from './DemoProfile';
import { useResource } from '../shared/useResource';

/**
 * Trang đăng nhập demo bằng danh sách hồ sơ Amazon.
 * Đầu vào: context cấu hình/hồ sơ. Đầu ra: trang chọn user; lưu lựa chọn rồi chuyển về trang chủ.
 */
export function LoginPage() {
  const profile = useDemoProfile();
  const navigate = useNavigate();
  /** Đầu vào: user_id trong danh sách. Đầu ra: cập nhật phiên demo rồi điều hướng về trang chủ. */
  function login(userId: string) {
    profile.selectUser(userId);
    navigate('/', { replace: true });
  }
  return <div className="login-page">
    <Link className="back-link" to="/"><ArrowLeft aria-hidden="true" /> Về trang chủ</Link>
    <div className="login-layout">
      <aside className="login-art" aria-label="GameShelf">
        <div className="login-art-copy"><Gamepad2 aria-hidden="true" /><p>Thế giới game.<br />Dành riêng cho bạn.</p></div>
      </aside>
      <section className="login-panel" aria-labelledby="login-title">
        <p className="login-eyebrow">CHÀO MỪNG ĐẾN GAMESHELF</p>
        <h1 id="login-title">{profile.userId ? 'Đổi người dùng' : 'Đăng nhập'}</h1>
        <p className="muted">Chọn một hồ sơ để vào trang chủ và xem sản phẩm dành cho bạn.</p>
        <p className="login-demo-note">Đây là chế độ demo sử dụng hồ sơ Amazon, không cần mật khẩu.</p>
        {profile.loading ? <p role="status">Đang tải cấu hình đăng nhập…</p>
          : profile.error ? <div role="alert"><p>Chưa tải được cấu hình đăng nhập.</p><button onClick={profile.retry}>Thử lại</button></div>
          : !profile.enabled ? <div className="login-unavailable"><p>Đăng nhập demo hiện chưa được bật.</p><Link className="button" to="/explore">Khám phá sản phẩm</Link></div>
          : <UserPicker current={profile.userId} onSelect={login} />}
      </section>
    </div>
  </div>;
}

/**
 * Hiển thị danh sách user_id có cuộn và phân trang.
 * Đầu vào: current: ID đang chọn; onSelect(value): callback nhận ID được chọn.
 * Đầu ra: JSX bộ chọn; tải tối đa 50 người dùng mỗi trang.
 */
function UserPicker({ onSelect, current }: { onSelect: (value: string) => void; current: string }) {
  const [offset, setOffset] = useState(0);
  const params = new URLSearchParams({ offset: String(offset) });
  const { data, error, retry } = useResource<{ users: string[]; total: number; next_offset: number | null }>(`/api/auth/users?${params}`);
  return <div className="user-picker">
    {error ? <div role="alert"><p>Chưa tải được danh sách người dùng.</p><button onClick={retry}>Thử lại danh sách</button></div>
      : !data ? <p role="status">Đang tải người dùng…</p>
      : <>
        <p className="muted" role="status">{data.total.toLocaleString('vi-VN')} người dùng</p>
        <div className="user-options" key={offset} role="group" aria-label="Chọn người dùng">
          {data.users.map(user => <button key={user} aria-label={user} aria-pressed={user === current} onClick={() => onSelect(user)}><span>{user}</span><ArrowRight aria-hidden="true" /></button>)}
          {!data.users.length && <p>Chưa có người dùng trong danh sách.</p>}
        </div>
        {(offset > 0 || data.next_offset !== null) && <div className="user-pages">
          <button disabled={offset === 0} onClick={() => setOffset(value => Math.max(0, value - 50))}>Trước</button>
          <span>{offset + 1}–{offset + data.users.length}</span>
          <button disabled={data.next_offset === null} onClick={() => setOffset(data.next_offset!)}>Sau</button>
        </div>}
      </>}
  </div>;
}
