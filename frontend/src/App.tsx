import { useState, type FormEvent } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faGamepad, faCompass, faHouse, faSun, faMoon, faMagnifyingGlass, faChartSimple } from '@fortawesome/free-solid-svg-icons';
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { CatalogPage } from './products/CatalogPage';
import { HomePage } from './products/HomePage';
import { ProductDetailPage } from './products/ProductDetailPage';
import { UserMenu } from './DemoProfile';
import { ModelPage } from './products/ModelPage';

export function App() {
  const [theme, setTheme] = useState(document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light');
  const location = useLocation();
  function selectTheme(next: string) {
    setTheme(next);
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem('gameshelf-theme', next); } catch { /* Browsing still works when storage is blocked. */ }
  }
  return <div className="store-shell">
    <a className="skip-link" href="#main">Đến nội dung chính</a>
    <header className="store-header">
      <Link className="brand" to="/" aria-label="GameShelf"><FontAwesomeIcon icon={faGamepad} aria-hidden="true" /><span className="brand-name">GameShelf</span></Link>
      <GlobalSearch key={new URLSearchParams(location.search).get('q') ?? ''} />
      <div className="account-actions"><div className="theme-switch" role="group" aria-label="Giao diện sáng tối">{[['light', 'Sáng'], ['dark', 'Tối']].map(([value, label]) => <button key={value} title={label} aria-label={label} aria-pressed={theme === value} onClick={() => selectTheme(value)}><FontAwesomeIcon icon={value === 'light' ? faSun : faMoon} aria-hidden="true" /></button>)}</div><UserMenu /></div>
    </header>
    <aside className="store-sidebar"><nav aria-label="Điều hướng chính">
      <NavLink to="/" end><FontAwesomeIcon icon={faHouse} aria-hidden="true" /><span>Trang chủ</span></NavLink>
      <NavLink to="/explore"><FontAwesomeIcon icon={faCompass} aria-hidden="true" /><span>Khám phá</span></NavLink>
      <NavLink to="/models"><FontAwesomeIcon icon={faChartSimple} aria-hidden="true" /><span>Mô hình</span></NavLink>
    </nav></aside>
    <div className="store-content"><main id="main" className="container"><Routes>
      <Route path="/" element={location.search ? <Navigate replace to={`/explore${location.search}`} /> : <HomePage />} />
      <Route path="/explore" element={<CatalogPage />} />
      <Route path="/products/:asin" element={<ProductDetailPage />} />
      <Route path="/models" element={<ModelPage />} />
      <Route path="*" element={<div className="status-panel"><h1>Trang không tồn tại</h1><Link to="/">Về trang chủ</Link></div>} />
    </Routes></main>
    <footer className="container site-footer"><p>GameShelf — Khám phá game và phụ kiện.</p><p>Dữ liệu Amazon. Thông tin sản phẩm có thể đã thay đổi.</p></footer></div>
  </div>;
}

function GlobalSearch() {
  const location = useLocation();
  const navigate = useNavigate();
  const q = new URLSearchParams(location.search).get('q') ?? '';
  const [search, setSearch] = useState(q);
  function submit(event: FormEvent) {
    event.preventDefault();
    const params = new URLSearchParams(location.pathname === '/explore' ? location.search : '');
    const value = search.trim().replaceAll('\0', '');
    if (value) params.set('q', value); else params.delete('q');
    params.delete('page');
    navigate(`/explore${params.size ? `?${params}` : ''}`);
  }
  return <form className="global-search" role="search" onSubmit={submit}>
        <label className="input-with-icon"><span className="sr-only">Tên sản phẩm</span><FontAwesomeIcon icon={faMagnifyingGlass} aria-hidden="true" /><input name="q" type="search" placeholder="Tìm game, tay cầm, phụ kiện…" value={search} maxLength={200} onChange={event => setSearch(event.target.value)} /></label>
        <button type="submit" aria-label="Tìm kiếm"><FontAwesomeIcon icon={faMagnifyingGlass} aria-hidden="true" /></button>
      </form>;
}
