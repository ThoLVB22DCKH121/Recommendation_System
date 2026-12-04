import { useRef, useState } from 'react';
import { Classic } from '@theme-toggles/react';
import '@theme-toggles/react/styles/classic.css';
import { Gamepad2, Compass, House, Search } from 'lucide-react';
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { CatalogPage } from './products/CatalogPage';
import { HomePage } from './home/HomePage';
import { ProductDetailPage } from './products/ProductDetailPage';
import { LoginPage } from './session/LoginPage';
import { UserAccountLink } from './session/UserAccount';
import { RecommendationListPage } from './recommendations/RecommendationListPage';

/**
 * Ghép khung giao diện, tìm kiếm, hồ sơ và các route.
 * Đầu vào: Không có props; đọc location và theme của document.
 * Đầu ra: JSX ứng dụng với header, điều hướng ngang, nội dung theo route và footer.
 */
export function App() {
  const [theme, setTheme] = useState(document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light');
  const location = useLocation();
  /**
   * Áp dụng giao diện sáng hoặc tối.
   * Đầu vào: next: light hoặc dark từ nút chọn theme.
   * Đầu ra: void; cập nhật state, thuộc tính document và lưu localStorage nếu khả dụng.
   */
  function selectTheme(next: 'light' | 'dark') {
    setTheme(next);
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('gameshelf-theme', next); } catch { /* Vẫn đổi theme khi trình duyệt chặn lưu trữ. */ }
  }
  return <div className="store-shell">
    <a className="skip-link" href="#main">Đến nội dung chính</a>
    <header className="store-header">
      <Link className="brand" to="/" aria-label="GameShelf"><span className="brand-mark"><Gamepad2 aria-hidden="true" /></span><span className="brand-name">Game<span>Shelf</span></span></Link>
      <nav className="primary-nav" aria-label="Điều hướng chính">
        <NavLink to="/" end><House aria-hidden="true" /><span>Trang chủ</span></NavLink>
        <NavLink to="/explore"><Compass aria-hidden="true" /><span>Khám phá</span></NavLink>
      </nav>
      <GlobalSearch key={new URLSearchParams(location.search).get('q') ?? ''} />
      <div className="account-actions">
        <Classic className="theme-toggle" toggled={theme === 'dark'} duration={400}
          aria-label="Giao diện tối" title={theme === 'dark' ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối'}
          onClick={() => selectTheme(theme === 'dark' ? 'light' : 'dark')} />
        <UserAccountLink />
      </div>
    </header>

    <div className="store-content"><main id="main" className="container"><Routes>
      <Route path="/" element={location.search ? <Navigate replace to={`/explore${location.search}`} /> : <HomePage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/explore" element={<CatalogPage />} />
      <Route path="/recommendations" element={<RecommendationListPage />} />
      <Route path="/products/:parent_asin" element={<ProductDetailPage />} />
      <Route path="*" element={<div className="status-panel"><h1>Trang không tồn tại</h1><Link to="/">Về trang chủ</Link></div>} />
    </Routes></main>
    <footer className="container site-footer"><p>GameShelf — Khám phá game và phụ kiện.</p><p>Dữ liệu Amazon. Thông tin sản phẩm có thể đã thay đổi.</p></footer></div>
  </div>;
}

/**
 * Hiển thị tìm kiếm và từ khóa gợi ý khi ô tìm kiếm trống.
 * Đầu vào: Không có props; lấy từ khóa ban đầu từ URL.
 * Đầu ra: JSX form điều hướng tới danh mục khi gửi tìm kiếm.
 */
function GlobalSearch() {
  const location = useLocation();
  const navigate = useNavigate();
  const q = new URLSearchParams(location.search).get('q') ?? '';
  const [search, setSearch] = useState(q);
  const [open, setOpen] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  /**
   * Chuẩn hóa từ khóa và chuyển tới kết quả tìm kiếm.
   * Đầu vào: term: từ khóa người dùng nhập hoặc chọn.
   * Đầu ra: void; giữ bộ lọc khi đang khám phá, xóa trang cũ, đóng gợi ý và cập nhật URL.
   */
  function runSearch(term: string) {
    // Giữ bộ lọc tại trang khám phá, nhưng bỏ trang cũ khi đổi từ khóa.
    const params = new URLSearchParams(location.pathname === '/explore' ? location.search : '');
    const value = term.trim().replaceAll('\0', '');
    if (value) params.set('q', value); else params.delete('q');
    params.delete('page');
    setSearch(value);
    setOpen(false);
    input.current?.blur();
    navigate(`/explore${params.size ? `?${params}` : ''}`);
  }
  return <form className="global-search" role="search" onSubmit={event => { event.preventDefault(); runSearch(search); }}
    onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false); }}
    onKeyDown={event => { if (event.key === 'Escape') { setOpen(false); input.current?.focus(); } }}>
    <div className="search-surface">
      <label className="input-with-icon"><span className="sr-only">Tên sản phẩm</span><Search aria-hidden="true" />
        <input ref={input} name="q" type="search" autoComplete="off" placeholder="Hôm nay bạn muốn chơi gì?" value={search} maxLength={200}
          onFocus={() => setOpen(true)} onChange={event => { setSearch(event.target.value); setOpen(true); }} /></label>
    </div>
    {open && !search.trim() && <div className="search-suggestions" role="group" aria-label="Gợi ý từ khóa">
      <p>Bắt đầu khám phá</p>
      <div>{['Nintendo Switch', 'Mario', 'PlayStation', 'Xbox'].map(term => <button type="button" key={term} onClick={() => runSearch(term)}>{term}</button>)}</div>
      <span>Tìm theo tên game, máy chơi game hoặc phụ kiện.</span>
    </div>}
  </form>;
}
