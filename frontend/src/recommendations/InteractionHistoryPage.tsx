import { useEffect, useRef } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useDemoProfile } from '../session/DemoProfile';
import { useResource } from '../shared/useResource';
import { ApiError } from '../shared/api';
import { ProductCard } from '../products/ProductCard';
import type { ProductPage } from '../products/types';

/**
 * Chỉ tải lịch sử sau khi có hồ sơ demo.
 * Đầu vào: context hồ sơ; đầu ra: trang lịch sử hoặc trạng thái tải, lỗi, lời mời đăng nhập.
 */
export function InteractionHistoryPage() {
  const profile = useDemoProfile();
  if (profile.loading) return <p className="status-panel" role="status">Đang tải hồ sơ…</p>;
  if (profile.error) return <div className="status-panel" role="alert"><p>Chưa tải được hồ sơ.</p><button onClick={profile.retry}>Thử lại</button></div>;
  if (!profile.userId) return <div className="status-panel"><h1>Lịch sử tương tác</h1><p>Đăng nhập bằng hồ sơ demo để xem sản phẩm đã tương tác.</p><Link className="button" to="/login">Đăng nhập</Link></div>;
  return <InteractionHistoryList userId={profile.userId} />;
}

/**
 * Phân trang lịch sử LightGCN, giữ trang khi quay lại từ chi tiết sản phẩm.
 * Đầu vào: userId, page từ URL; đầu ra: 10 thẻ/trang theo thứ tự API, 5 thẻ/hàng desktop.
 */
function InteractionHistoryList({ userId }: { userId: string }) {
  const [params, setParams] = useSearchParams();
  const previousUser = useRef(userId);
  const requested = Number(params.get('page') ?? 1);
  const changedUser = previousUser.current !== userId;
  const page = !changedUser && Number.isInteger(requested) && requested >= 1 && requested <= 1000000 ? requested : 1;
  // Đổi hồ sơ về trang đầu ngay, tránh tải trang của người dùng trước.
  useEffect(() => {
    if (previousUser.current !== userId) {
      previousUser.current = userId;
      setParams({}, { replace: true });
    }
  }, [userId, setParams]);
  useEffect(() => { window.scrollTo(0, 0); }, [page, userId]);
  const query = new URLSearchParams({ user_id: userId, limit: '10', page: String(page) });
  const { data, error, retry } = useResource<ProductPage>(`/api/recommendations/history?${query}`);
  const backTo = `/history?page=${page}`;
  /** Đầu vào: trang đích; đầu ra: cập nhật URL để tải đúng trang lịch sử. */
  function changePage(value: number) {
    setParams(value === 1 ? {} : { page: String(value) });
  }
  return <>
    <header className="intro"><h1>Lịch sử tương tác</h1>
      <p>Các sản phẩm hồ sơ đã tương tác trong dữ liệu Amazon.</p>
      <p className="muted">Nguồn: tập train LightGCN · Giá hiển thị theo catalog.</p>
    </header>
    <section aria-label="Danh sách lịch sử tương tác" aria-busy={!data && !error}>
      {error ? <div className="status-panel" role="alert">
        <p>{error instanceof ApiError && error.status === 404 ? 'Không tìm thấy lịch sử của hồ sơ này.' : 'Chưa tải được lịch sử tương tác.'}</p>
        <button onClick={retry}>Thử lại lịch sử</button>
      </div>
        : !data ? <p role="status">Đang tải lịch sử tương tác…</p>
        : !data.items.length ? <div className="status-panel"><p>{data.total ? 'Không có sản phẩm ở trang này.' : 'Hồ sơ chưa có lịch sử tương tác.'}</p>
          {page > 1 ? <button onClick={() => changePage(1)}>Về trang đầu</button> : <Link className="button" to="/">Về trang chủ</Link>}
        </div>
        : <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-5">{data.items.map(product => <ProductCard key={product.parent_asin} product={product} backTo={backTo} />)}</div>}
      {data && data.total > 0 && <nav className="pagination" aria-label="Phân trang lịch sử">
        <button disabled={page <= 1} onClick={() => changePage(page - 1)}>Trang trước</button>
        <span>Trang {page.toLocaleString('vi-VN')} / {data.total_pages.toLocaleString('vi-VN')}</span>
        <button disabled={page >= data.total_pages || page >= 1000000} onClick={() => changePage(page + 1)}>Trang sau</button>
      </nav>}
    </section>
  </>;
}
