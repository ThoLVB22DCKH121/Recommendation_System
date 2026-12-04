import { Link, useNavigate } from 'react-router-dom';
import { LogOut, UserRound } from 'lucide-react';
import { useDemoProfile } from './DemoProfile';

/** Đầu vào: context hồ sơ. Đầu ra: liên kết đăng nhập/đổi người dùng và nút đăng xuất về trang đăng nhập. */
export function UserAccountLink() {
  const profile = useDemoProfile();
  const navigate = useNavigate();
  /** Đầu vào: không có. Đầu ra: xóa hồ sơ khỏi phiên và chuyển về /login. */
  function logout() {
    profile.selectUser('');
    navigate('/login', { replace: true });
  }
  const label = profile.userId ? 'Đổi người dùng' : 'Đăng nhập';
  return <><Link className="user-trigger" to="/login" aria-label="Tài khoản" title={label}>
    <UserRound aria-hidden="true" /><span className="user-label">{label}</span>
  </Link>
    {profile.userId && <button className="user-trigger" onClick={logout} aria-label="Đăng xuất" title="Đăng xuất">
      <LogOut aria-hidden="true" />
    </button>}
  </>;
}
