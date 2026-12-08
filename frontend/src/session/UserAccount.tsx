import { Link, useNavigate } from 'react-router-dom';
import { LogOut, UserRound } from 'lucide-react';
import { useDemoProfile } from './DemoProfile';

/** Đầu vào: context hồ sơ. Đầu ra: biểu tượng hồ sơ và nút đăng xuất khi đã đăng nhập; liên kết đăng nhập khi là khách. */
export function UserAccountLink() {
  const profile = useDemoProfile();
  const navigate = useNavigate();
  /** Đầu vào: không có. Đầu ra: xóa hồ sơ khỏi phiên và chuyển về /login. */
  function logout() {
    profile.selectUser('');
    navigate('/login', { replace: true });
  }
  if (profile.userId) return <>
    <Link to="/account" className="user-trigger" aria-label={`Tài khoản: ${profile.userId}`} title={profile.userId}>
      <UserRound aria-hidden="true" />
    </Link>
    <button className="user-trigger" onClick={logout} aria-label="Đăng xuất" title="Đăng xuất">
      <LogOut aria-hidden="true" />
    </button>
  </>;
  return <Link className="user-trigger" to="/login" aria-label="Tài khoản" title="Đăng nhập">
    <UserRound aria-hidden="true" /><span className="user-label">Đăng nhập</span>
  </Link>;
}
