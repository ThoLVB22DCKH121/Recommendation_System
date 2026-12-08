import { Link } from 'react-router-dom';
import type { Product } from './types';
import { ProductImage, productImageUrls } from './ProductImage';
import { ProductActions } from '../shop/ProductActions';
import { Rating } from './Rating';
import { formatPrice } from './price';

/**
 * Hiển thị thẻ sản phẩm và giữ địa chỉ quay lại danh sách.
 * Đầu vào: product: Product; backTo: đường dẫn danh sách hiện tại.
 * Đầu ra: thẻ sản phẩm với ảnh đại diện cố định, tên, giá và đánh giá.
 */
export function ProductCard({ product, backTo }: { product: Product; backTo: string }) {
  const price = formatPrice(product.price);
  const image = productImageUrls(product.images)[0] ?? null;
  return <article className="product-card">
    <Link to={`/products/${encodeURIComponent(product.parent_asin)}`} state={{ backTo }} className="product-link">
      <div className="card-preview">
        <ProductImage src={image} title={product.title} />
      </div>
      <h3>{product.title}</h3>
    </Link>
    <p className="muted text-sm">{product.main_category || 'Chưa phân loại'}</p>
    <div className="card-meta"><Rating value={product.average_rating} />
      {price ? <strong className="product-price">{price} <span>USD</span></strong> : <span className="muted text-sm">Chưa có giá</span>}
    </div>
    <ProductActions product={product} compact />
  </article>;
}
