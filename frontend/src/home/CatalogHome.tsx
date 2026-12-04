import { Link } from 'react-router-dom';
import { useResource } from '../shared/useResource';
import { groupTitles } from '../products/catalogGroups';
import { type ProductPage } from '../products/types';
import { ProductShelfTrack } from '../products/ProductShelfTrack';
import { HomeBanner } from './HomeBanner';

/**
 * Hiển thị danh mục thông thường khi chưa chọn hồ sơ demo.
 * Đầu vào: Không có props; dùng các nhóm sản phẩm đã khai báo.
 * Đầu ra: JSX mỗi danh mục một hàng; chỉ gọi API sản phẩm.
 */
export function CatalogHome() {
  return <div className="home-page">
    <HomeBanner />
    {Object.entries(groupTitles).map(([group, title]) => <CatalogShelf key={group} group={group} title={title} />)}
  </div>;
}

/**
 * Tải một hàng danh mục, xử lý tải/lỗi độc lập và bỏ qua nhóm rỗng.
 * Đầu vào: group là mã bộ lọc; title là tên danh mục.
 * Đầu ra: JSX tối đa 8 sản phẩm với liên kết xem tất cả; null nếu nhóm không có sản phẩm.
 */
function CatalogShelf({ group, title }: { group: string; title: string }) {
  const query = new URLSearchParams({ group, page_size: '8' });
  const { data, error, retry } = useResource<ProductPage>(`/api/products?${query}`);
  if (data && !data.items.length) return null;
  return <section className="product-shelf" aria-label={title} aria-busy={!data && !error}>
    <div className="shelf-heading"><h2>{title}</h2><Link className="see-all" to={`/explore?group=${group}`}>Xem tất cả</Link></div>
    {error ? <div className="status-panel" role="alert"><p>Chưa tải được sản phẩm trong danh mục.</p><button onClick={retry}>Thử lại</button></div>
      : !data ? <p role="status">Đang tải sản phẩm…</p>
      : <ProductShelfTrack products={data.items} backTo="/" />}
  </section>;
}
