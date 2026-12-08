import { useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Check, CreditCard } from 'lucide-react';
import { cartTotal, money, useShop } from './ShopProvider';

/** Đầu vào: giỏ và thông tin form. Đầu ra: đơn mô phỏng, không gọi API thanh toán. */
export function CheckoutPage() {
  const shop = useShop();
  const navigate = useNavigate();
  const submitting = useRef(false);
  const [error, setError] = useState('');
  /** Đầu vào: sự kiện gửi form hợp lệ. Đầu ra: lưu đơn một lần và chuyển tới trang xác nhận. */
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    const form = new FormData(event.currentTarget);
    const recipient = String(form.get('recipient') || '').trim();
    const city = String(form.get('city') || '').trim();
    const address = String(form.get('address') || '').trim();
    if (!recipient || !city || !address) { setError('Vui lòng điền đầy đủ thông tin nhận hàng mô phỏng.'); return; }
    submitting.current = true;
    try { const id = shop.placeOrder(recipient, city); navigate(`/orders/${id}`, { replace: true }); }
    catch { submitting.current = false; setError('Chưa thể tạo đơn. Vui lòng kiểm tra lại giỏ hàng.'); }
  }
  if (!shop.cart.length) return <div className="shop-empty"><h1>Chưa có sản phẩm để đặt hàng</h1><Link className="button primary" to="/explore">Khám phá sản phẩm</Link></div>;
  return <><Link className="back-link" to="/cart"><ArrowLeft aria-hidden="true" /> Về giỏ hàng</Link><header className="intro shop-heading"><p className="eyebrow">HOÀN TẤT LỰA CHỌN</p><h1>Đặt hàng mô phỏng</h1><p>Không thu tiền. Bạn có thể sử dụng thông tin giả để trải nghiệm.</p></header>
    <ol className="checkout-steps" aria-label="Tiến trình đặt hàng"><li><Check aria-hidden="true" /> Giỏ hàng</li><li aria-current="step">02 · Thông tin</li><li>03 · Hoàn tất</li></ol>
    <form className="shop-layout" onSubmit={submit}><section className="checkout-form"><h2>Thông tin nhận hàng</h2><p className="muted">Các trường bên dưới là bắt buộc. Địa chỉ chi tiết không được lưu sau khi tạo đơn.</p>
      <label>Họ và tên<input name="recipient" autoComplete="off" required maxLength={80} placeholder="Ví dụ: Nguyễn An" /></label>
      <label>Tỉnh / Thành phố<input name="city" autoComplete="off" required maxLength={80} placeholder="Ví dụ: Hà Nội" /></label>
      <label>Địa chỉ mô phỏng<input name="address" autoComplete="off" required maxLength={200} placeholder="Ví dụ: 12 Đường GameShelf" /></label>
      <div className="payment-note"><CreditCard aria-hidden="true" /><div><h3>Thanh toán mô phỏng</h3><p>Không yêu cầu thẻ hoặc tài khoản ngân hàng.</p></div></div>
      <label className="checkbox-label"><input type="checkbox" required /> Tôi hiểu đây là đơn hàng mô phỏng, không có giao dịch thực tế.</label>
      {error && <p role="alert">{error}</p>}
    </section><aside className="order-summary"><p className="eyebrow">KIỂM TRA LẦN CUỐI</p><h2>Sản phẩm đã chọn</h2>
      {shop.cart.map(item => <div key={item.product.parent_asin}><span className="summary-title">{item.product.title} <small>× {item.quantity}</small></span></div>)}
      <div><span>Vận chuyển mô phỏng</span><span>Miễn phí</span></div><div className="summary-total"><span>Tổng cộng</span><strong>{money(cartTotal(shop.cart))}</strong></div>
      <button type="submit" className="primary checkout-link">Xác nhận đơn mô phỏng</button><p className="muted">Đơn chỉ được lưu trong trình duyệt này.</p></aside></form>
  </>;
}
