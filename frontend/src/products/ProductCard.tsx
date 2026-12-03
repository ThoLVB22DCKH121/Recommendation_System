import { Link } from 'react-router-dom';
import type { Product } from './api';
import { ProductImage } from './ProductImage';
import { Rating } from './Rating';
import { formatPrice } from './price';

/**
 * Hiển thị thẻ sản phẩm và giữ địa chỉ quay lại danh sách.
 * Đầu vào: product: Product; backTo: đường dẫn danh sách hiện tại.
 * Đầu ra: JSX thẻ ảnh, tên, danh mục, điểm sao, giá USD và liên kết chi tiết.
 */
export function ProductCard({ product, backTo }: { product: Product; backTo: string }) {
  const price = formatPrice(product.price);
  return <article className="product-card">
    <Link to={`/products/${encodeURIComponent(product.parent_asin)}`} state={{ backTo }} className="product-link">
      <ProductImage src={product.image_url} title={product.title} />
      <h3>{product.title}</h3>
    </Link>
    <p className="muted text-sm">{product.main_category || 'Chưa phân loại'}</p>
    <div className="card-meta"><Rating value={product.average_rating} />
      {price ? <strong className="product-price">{price} <span>USD</span></strong> : <span className="muted text-sm">Chưa có giá</span>}
    </div>
  </article>;
}
