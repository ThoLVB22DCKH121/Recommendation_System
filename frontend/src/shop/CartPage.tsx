import { Link } from 'react-router-dom';
import { ArrowRight, Minus, Plus, ShoppingBag, Trash2 } from 'lucide-react';
import { ProductImage, productImageUrls } from '../products/ProductImage';
import { cartTotal, money, priceCents, useShop } from './ShopProvider';

/** Đầu vào: giỏ hiện tại. Đầu ra: chỉnh số lượng, xóa sản phẩm và tổng tiền USD mô phỏng. */
export function CartPage() {
  const shop = useShop();
  return <><header className="intro shop-heading"><p className="eyebrow">MỘT BƯỚC GẦN HƠN</p><h1>Giỏ hàng của bạn</h1><p>{shop.cart.reduce((sum, item) => sum + item.quantity, 0)} sản phẩm · Giá tham khảo từ dữ liệu Amazon.</p></header>
    {!shop.cart.length ? <div className="shop-empty"><ShoppingBag aria-hidden="true" /><h2>Giỏ hàng đang chờ bạn</h2><p>Khám phá game và phụ kiện cho góc chơi của mình.</p><Link className="button primary" to="/explore">Tiếp tục khám phá</Link></div>
      : <div className="shop-layout"><div className="cart-list">{shop.cart.map(({ product, quantity }) => <article className="cart-row" key={product.parent_asin}>
        <Link to={`/products/${encodeURIComponent(product.parent_asin)}`} state={{ backTo: '/cart' }}><ProductImage src={productImageUrls(product.images)[0] ?? null} title={product.title} /></Link>
        <div className="cart-info"><p className="eyebrow">{product.main_category || 'GAME & PHỤ KIỆN'}</p><Link to={`/products/${encodeURIComponent(product.parent_asin)}`} state={{ backTo: '/cart' }}><h2>{product.title}</h2></Link>
          <p className="muted">{money(priceCents(product.price) ?? 0)} / sản phẩm</p>
          <div className="quantity-control" role="group" aria-label={`Số lượng ${product.title}`}>
            <button aria-label="Giảm số lượng" disabled={quantity <= 1} onClick={() => shop.quantity(product.parent_asin, quantity - 1)}><Minus aria-hidden="true" /></button>
            <span aria-live="polite">{quantity}</span>
            <button aria-label="Tăng số lượng" disabled={quantity >= 99} onClick={() => shop.quantity(product.parent_asin, quantity + 1)}><Plus aria-hidden="true" /></button>
          </div>
        </div><div className="cart-row-end"><strong>{money((priceCents(product.price) ?? 0) * quantity)}</strong><button className="icon-button" aria-label={`Xóa ${product.title}`} onClick={() => shop.quantity(product.parent_asin, 0)}><Trash2 aria-hidden="true" /></button></div>
      </article>)}<Link className="back-link" to="/explore">Tiếp tục mua sắm <ArrowRight aria-hidden="true" /></Link></div>
      <aside className="order-summary"><p className="eyebrow">TỔNG QUAN</p><h2>Đơn hàng của bạn</h2><div><span>Tạm tính</span><strong>{money(cartTotal(shop.cart))}</strong></div><div><span>Vận chuyển mô phỏng</span><span>Miễn phí</span></div><div className="summary-total"><span>Tổng cộng</span><strong>{money(cartTotal(shop.cart))}</strong></div><Link className="button primary checkout-link" to="/checkout">Tiến hành đặt hàng <ArrowRight aria-hidden="true" /></Link><p className="muted">Đây là trải nghiệm mô phỏng. Không thu tiền và không giao hàng thực tế.</p></aside></div>}
  </>;
}
