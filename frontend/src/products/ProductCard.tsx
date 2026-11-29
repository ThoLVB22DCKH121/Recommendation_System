import { Link } from 'react-router-dom';
import type { Product } from './api';
import { ProductImage } from './ProductImage';
import { Rating } from './Rating';

/**
 * Hiển thị thẻ sản phẩm và giữ địa chỉ quay lại danh sách.
 * Đầu vào: product: Product; backTo: đường dẫn danh sách hiện tại.
 * Đầu ra: JSX thẻ ảnh, tên, danh mục, đánh giá và liên kết chi tiết.
 */
export function ProductCard({ product, backTo }: { product: Product; backTo: string }) {
  return <article className="product-card">
    <Link to={`/products/${encodeURIComponent(product.parent_asin)}`} state={{ backTo }} className="product-link">
      <ProductImage src={product.image_url} title={product.title} />
      <h3>{product.title}</h3>
    </Link>
    <p className="muted text-sm">{product.main_category || 'Chưa phân loại'}</p>
    <Rating value={product.average_rating} count={product.rating_number} />
  </article>;
}
