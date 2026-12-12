import { Link } from 'react-router-dom';
import { useResource } from '../shared/useResource';
import type { ProductPage } from '../products/types';
import { ProductShelfTrack } from '../products/ProductShelfTrack';

/**
 * Hiển thị lịch sử ngay dưới hàng đề xuất, độc lập với mô hình đang chọn.
 * Đầu vào: userId của hồ sơ đã đăng nhập; đầu ra: hàng sản phẩm train LightGCN và liên kết xem tất cả.
 */
export function InteractionHistoryShelf({ userId }: { userId: string }) {
  const query = new URLSearchParams({ user_id: userId, limit: '10', page: '1' });
  const { data, error, retry } = useResource<ProductPage>(`/api/recommendations/history?${query}`);
  return <section className="product-shelf" aria-label="Lịch sử tương tác" aria-busy={!data && !error}>
    <div className="shelf-heading">
      <div><h2>Lịch sử tương tác</h2><p className="muted">Các sản phẩm hồ sơ đã tương tác trong dữ liệu Amazon.</p></div>
      <Link className="see-all" to="/history">Xem tất cả</Link>
    </div>
    {error ? <div className="status-panel" role="alert"><p>Chưa tải được lịch sử tương tác.</p><button onClick={retry}>Thử lại lịch sử</button></div>
      : !data ? <p role="status">Đang tải lịch sử tương tác…</p>
      : !data.items.length ? <p className="muted">Hồ sơ chưa có lịch sử tương tác.</p>
      : <ProductShelfTrack key={userId} products={data.items} backTo="/" />}
  </section>;
}
