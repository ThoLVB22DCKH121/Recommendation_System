import { Heart, ShoppingBag } from 'lucide-react';
import type { Product } from '../products/types';
import { priceCents, useShop } from './ShopProvider';

/** Đầu vào: sản phẩm và cách hiển thị. Đầu ra: nút yêu thích/thêm giỏ, chặn giá chưa có. */
export function ProductActions({ product, compact = false }: { product: Product; compact?: boolean }) {
  const shop = useShop();
  const saved = shop.favorites.some(item => item.parent_asin === product.parent_asin);
  const hasPrice = priceCents(product.price) !== null;
  return <div className={`product-actions ${compact ? 'compact' : ''}`}>
    <button className="primary add-cart" disabled={!hasPrice} onClick={() => shop.add(product)}
      title={hasPrice ? 'Thêm vào giỏ hàng mô phỏng' : 'Sản phẩm chưa có giá'}>
      <ShoppingBag aria-hidden="true" />{hasPrice ? 'Thêm vào giỏ' : 'Chưa có giá'}
    </button>
    <button className="favorite-action" aria-label={saved ? 'Bỏ yêu thích' : 'Lưu yêu thích'} aria-pressed={saved}
      onClick={() => shop.toggleFavorite(product)}><Heart aria-hidden="true" fill={saved ? 'currentColor' : 'none'} /></button>
  </div>;
}
