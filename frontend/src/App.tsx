import { useRef, useState } from 'react';
import { Gamepad2, Compass, House, Search, Heart, ShoppingBag } from 'lucide-react';
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { CatalogPage } from './products/CatalogPage';
import { HomePage } from './home/HomePage';
import { ProductDetailPage } from './products/ProductDetailPage';
import { LoginPage } from './session/LoginPage';
import { UserAccountLink } from './session/UserAccount';
import { useShop } from './shop/ShopProvider';
import { FavoritesPage } from './shop/FavoritesPage';
import { CartPage } from './shop/CartPage';
import { CheckoutPage } from './shop/CheckoutPage';
import { AccountPage, OrderPage } from './shop/AccountPage';
import { RecommendationListPage } from './recommendations/RecommendationListPage';
import { InteractionHistoryPage } from './recommendations/InteractionHistoryPage';

/**
 * Ghép khung giao diện, tìm kiếm, hồ sơ và các route.
 * Đầu vào: Không có props; đọc location hiện tại.
 * Đầu ra: JSX ứng dụng với header, điều hướng ngang, nội dung theo route và footer.
 */
export function App() {
  const shop = useShop();
  const cartCount = shop.cart.reduce((sum, item) => sum + item.quantity, 0);
  const location = useLocation();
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
        <Link className="user-trigger header-action" to="/favorites" aria-label="Yêu thích" title="Yêu thích"><Heart aria-hidden="true" />{shop.favorites.length > 0 && <span className="count-badge">{shop.favorites.length}</span>}</Link>
        <Link className="user-trigger header-action" to="/cart" aria-label="Giỏ hàng" title="Giỏ hàng"><ShoppingBag aria-hidden="true" />{cartCount > 0 && <span className="count-badge">{cartCount > 99 ? '99+' : cartCount}</span>}</Link>
        <UserAccountLink />
      </div>
    </header>

    <div className="store-content"><main id="main" className="container"><Routes>
      <Route path="/" element={location.search ? <Navigate replace to={`/explore${location.search}`} /> : <HomePage />} />
      <Route path="/favorites" element={<FavoritesPage />} />
      <Route path="/cart" element={<CartPage />} />
      <Route path="/checkout" element={<CheckoutPage />} />
      <Route path="/account" element={<AccountPage />} />
      <Route path="/orders/:orderId" element={<OrderPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/explore" element={<CatalogPage />} />
      <Route path="/recommendations" element={<RecommendationListPage />} />
      <Route path="/history" element={<InteractionHistoryPage />} />
      <Route path="/products/:parent_asin" element={<ProductDetailPage />} />
      <Route path="*" element={<div className="status-panel"><h1>Trang không tồn tại</h1><Link to="/">Về trang chủ</Link></div>} />
    </Routes></main>
    <footer className="container site-footer"><div><strong>GameShelf</strong><p>Góc chơi tiếp theo bắt đầu từ đây.</p></div><nav aria-label="Liên kết cuối trang"><Link to="/explore">Khám phá</Link><Link to="/favorites">Yêu thích</Link><Link to="/account">Đơn hàng</Link></nav><p>Dữ liệu Amazon · Mua sắm mô phỏng<br />Không thu tiền, không giao hàng thực tế.</p></footer></div>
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
          onClick={() => setOpen(true)} onFocus={() => setOpen(true)} onChange={event => { setSearch(event.target.value); setOpen(true); }} /></label>
    </div>
    {open && !search.trim() && <div className="search-suggestions" role="group" aria-label="Gợi ý từ khóa">
      <p>Bắt đầu khám phá</p>
      <div>{['Nintendo Switch', 'Mario', 'PlayStation', 'Xbox'].map(term => <button type="button" key={term} onClick={() => runSearch(term)}>{term}</button>)}</div>
      <span>Tìm theo tên game, máy chơi game hoặc phụ kiện.</span>
    </div>}
  </form>;
}
