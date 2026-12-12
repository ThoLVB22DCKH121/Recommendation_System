import { Link, useParams } from 'react-router-dom';
import { Check, Package, Heart, History, ShoppingBag, UserRound } from 'lucide-react';
import { useDemoProfile } from '../session/DemoProfile';
import { money, useShop } from './ShopProvider';

/** Đầu vào: hồ sơ và dữ liệu trình duyệt. Đầu ra: tổng quan tài khoản cùng lịch sử đơn mô phỏng. */
export function AccountPage() {
  const profile = useDemoProfile();
  const shop = useShop();
  return <><header className="intro shop-heading"><p className="eyebrow">KHÔNG GIAN CỦA BẠN</p><h1>Tài khoản & đơn hàng</h1><p>Những lựa chọn của bạn, ở cùng một nơi.</p></header>
    <section className="profile-panel"><div className="profile-avatar"><UserRound aria-hidden="true" /></div><div><h2>{profile.userId ? 'Hồ sơ demo' : 'Bạn đang khám phá với tư cách khách'}</h2><p className="profile-id">{profile.userId || 'Đăng nhập để xem gợi ý cá nhân hóa từ mô hình.'}</p></div>{profile.userId ? <Link className="button" to="/history"><History aria-hidden="true" /> Lịch sử tương tác</Link> : <Link className="button primary" to="/login">Chọn hồ sơ demo</Link>}</section>
    <div className="account-stats"><Link to="/favorites"><Heart aria-hidden="true" /><strong>{shop.favorites.length}</strong><span>Yêu thích</span></Link><Link to="/cart"><ShoppingBag aria-hidden="true" /><strong>{shop.cart.reduce((sum, item) => sum + item.quantity, 0)}</strong><span>Trong giỏ hàng</span></Link><a href="#orders"><Package aria-hidden="true" /><strong>{shop.orders.length}</strong><span>Đơn mô phỏng</span></a></div>
    <section id="orders" className="orders-section"><div className="shelf-heading"><h2>Đơn hàng của bạn</h2><span className="demo-badge">Mô phỏng</span></div><p className="muted">Lưu riêng theo hồ sơ trên trình duyệt này. Xóa dữ liệu trình duyệt sẽ xóa lịch sử.</p>
      {!shop.orders.length ? <div className="shop-empty"><Package aria-hidden="true" /><h3>Chưa có đơn hàng</h3><p>Đơn hàng đầu tiên sẽ xuất hiện ở đây.</p><Link className="button" to="/explore">Khám phá cửa hàng</Link></div> : <div className="orders-list">{shop.orders.map(order => <Link className="order-row" to={`/orders/${order.id}`} key={order.id}><div><strong>GS-{order.id.slice(0, 8).toUpperCase()}</strong><p>{new Date(order.createdAt).toLocaleDateString('vi-VN')} · {order.items.reduce((sum, item) => sum + item.quantity, 0)} sản phẩm</p></div><span className="demo-badge">Đã tạo mô phỏng</span><strong>{money(order.total)}</strong></Link>)}</div>}
    </section></>;
}

/** Đầu vào: mã đơn từ URL và kho hồ sơ. Đầu ra: xác nhận đơn đã lưu hoặc thông báo không tìm thấy. */
export function OrderPage() {
  const { orderId } = useParams();
  const { orders } = useShop();
  const order = orders.find(item => item.id === orderId);
  if (!order) return <div className="shop-empty"><Package aria-hidden="true" /><h1>Không tìm thấy đơn hàng</h1><p>Đơn có thể thuộc hồ sơ khác hoặc đã bị xóa khỏi trình duyệt.</p><Link className="button" to="/account">Về tài khoản</Link></div>;
  return <div className="confirmation"><div className="confirmation-icon"><Check aria-hidden="true" /></div><p className="eyebrow">CẢM ƠN BẠN ĐÃ TRẢI NGHIỆM</p><h1>Đã tạo đơn mô phỏng</h1><p>Không có khoản tiền nào được thu. Đơn không được giao thực tế.</p><section className="confirmation-card"><div className="shelf-heading"><h2>GS-{order.id.slice(0, 8).toUpperCase()}</h2><span className="demo-badge">Mô phỏng</span></div><p>{order.recipient} · {order.city}</p><p className="muted">{new Date(order.createdAt).toLocaleString('vi-VN')}</p>{order.items.map(item => <div className="order-item" key={item.product.parent_asin}><span>{item.product.title}</span><strong>× {item.quantity}</strong></div>)}<div className="summary-total"><span>Tổng giá trị mô phỏng</span><strong>{money(order.total)}</strong></div></section><div className="confirmation-actions"><Link className="button primary" to="/explore">Tiếp tục khám phá</Link><Link className="button" to="/account">Xem đơn hàng</Link></div></div>;
}
