import { Heart, ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { ProductCard } from '../products/ProductCard';
import { useShop } from './ShopProvider';

/** Đầu vào: danh sách đã lưu của hồ sơ. Đầu ra: lưới yêu thích hoặc hướng dẫn khám phá. */
export function FavoritesPage() {
  const { favorites } = useShop();
  return <><header className="intro shop-heading"><p className="eyebrow">BỘ SƯU TẬP CỦA BẠN</p><h1>Sản phẩm yêu thích</h1><p>{favorites.length} sản phẩm được lưu cho lần ghé thăm tiếp theo.</p></header>
    {favorites.length ? <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-5">{favorites.map(product => <ProductCard key={product.parent_asin} product={product} backTo="/favorites" />)}</div>
      : <div className="shop-empty"><Heart aria-hidden="true" /><h2>Dành chỗ cho món đồ bạn thích</h2><p>Chạm vào trái tim trên sản phẩm để lưu lại ở đây.</p><Link className="button primary" to="/explore">Khám phá sản phẩm <ArrowUpRight aria-hidden="true" /></Link></div>}
  </>;
}
