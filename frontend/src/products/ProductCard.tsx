import { Link } from 'react-router-dom';
import { useEffect, useState } from 'react';
import type { Product } from './types';
import { ProductImage } from './ProductImage';
import { Rating } from './Rating';
import { formatPrice } from './price';

/**
 * Hiển thị thẻ sản phẩm và giữ địa chỉ quay lại danh sách.
 * Đầu vào: product: Product; backTo: đường dẫn danh sách hiện tại.
 * Đầu ra: thẻ ảnh ngang; rê chuột chuyển ảnh, rời chuột về ảnh đầu; không autoplay trên cảm ứng.
 */
export function ProductCard({ product, backTo }: { product: Product; backTo: string }) {
  const price = formatPrice(product.price);
  const [hovered, setHovered] = useState(false);
  const [index, setIndex] = useState(0);
  const images = product.image_urls ?? [];
  useEffect(() => {
    // Chỉ chạy timer trên thẻ đang hover; tôn trọng tùy chọn giảm chuyển động.
    if (!hovered || images.length < 2 || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const timer = window.setInterval(() => setIndex(value => (value + 1) % images.length), 1500);
    return () => window.clearInterval(timer);
  }, [hovered, images.length]);
  return <article className="product-card"
    onPointerEnter={event => { if (event.pointerType === 'mouse') setHovered(true); }}
    onPointerLeave={() => { setHovered(false); setIndex(0); }}>
    <Link to={`/products/${encodeURIComponent(product.parent_asin)}`} state={{ backTo }} className="product-link">
      <div className="card-preview">
        <ProductImage src={images[index] ?? product.image_url} title={product.title} />
      </div>
      <h3>{product.title}</h3>
    </Link>
    <p className="muted text-sm">{product.main_category || 'Chưa phân loại'}</p>
    <div className="card-meta"><Rating value={product.average_rating} />
      {price ? <strong className="product-price">{price} <span>USD</span></strong> : <span className="muted text-sm">Chưa có giá</span>}
    </div>
  </article>;
}
