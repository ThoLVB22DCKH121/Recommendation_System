import { useEffect, useRef } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useDemoProfile } from '../DemoProfile';
import { useResource } from '../useResource';
import type { RecommendationPage } from './api';
import { ProductCard } from './ProductCard';

/**
 * Kiểm tra hồ sơ trước khi hiển thị danh sách cá nhân hóa.
 * Đầu vào: Không có props; đọc context hồ sơ.
 * Đầu ra: JSX trạng thái tải/lỗi, lời mời chọn hồ sơ hoặc RecommendationList.
 */
export function RecommendationListPage() {
  const profile = useDemoProfile();
  if (profile.loading) return <p className="status-panel" role="status">Đang tải hồ sơ…</p>;
  if (profile.error) return <div className="status-panel" role="alert"><p>Chưa tải được hồ sơ.</p><button onClick={profile.retry}>Thử lại</button></div>;
  if (!profile.userId) return <div className="status-panel"><h1>Dành cho bạn</h1><p>Chọn người dùng qua biểu tượng tài khoản để xem khuyến nghị cá nhân hóa.</p><Link className="button" to="/">Về trang chủ</Link></div>;
  return <RecommendationList userId={profile.userId} />;
}

/**
 * Phân trang khuyến nghị và quay về trang đầu khi đổi hồ sơ.
 * Đầu vào: userId: ID demo; page lấy từ URL.
 * Đầu ra: JSX tối đa 24 sản phẩm/trang; nút trang sau phụ thuộc has_more từ API.
 */
function RecommendationList({ userId }: { userId: string }) {
  const [params, setParams] = useSearchParams();
  const previousUser = useRef(userId);
  // Đổi hồ sơ phải dùng trang 1 ngay, tránh gửi request cho trang của hồ sơ trước.
  const requested = Number(params.get('page') ?? 1);
  const changedUser = previousUser.current !== userId;
  const page = !changedUser && Number.isInteger(requested) && requested >= 1 && requested <= 1000000 ? requested : 1;
  useEffect(() => {
    if (previousUser.current !== userId) {
      previousUser.current = userId;
      setParams({}, { replace: true });
    }
  }, [userId, setParams]);
  useEffect(() => { window.scrollTo(0, 0); }, [page, userId]);
  // API chịu trách nhiệm xếp hạng; giao diện giữ nguyên thứ tự items nhận được.
  const query = new URLSearchParams({ user_id: userId, limit: '24', page: String(page) });
  const { data, error, retry } = useResource<RecommendationPage>(`/api/recommendations?${query}`);
  const backTo = `/recommendations?page=${page}`;
  return <>
    <header className="intro"><h1>Dành cho bạn</h1>
      <p>{data?.reason === 'guest' ? 'Chọn hồ sơ demo qua biểu tượng tài khoản để xem khuyến nghị.' : data?.reason === 'unknown_user' ? 'Hồ sơ chưa có trong mô hình. Hãy chọn hồ sơ demo khác.' : 'Các sản phẩm được xếp theo mức độ phù hợp với hồ sơ của bạn.'}</p></header>
    <section aria-label="Danh sách khuyến nghị" aria-busy={!data && !error}>
      {error ? <div className="status-panel" role="alert"><p>Chưa tải được khuyến nghị.</p><button onClick={retry}>Thử lại khuyến nghị</button></div>
        : !data ? <p role="status">Đang tải khuyến nghị…</p>
        : !data.items.length ? <div className="status-panel"><p>Không còn sản phẩm gợi ý ở trang này.</p><button onClick={() => setParams({})}>Về trang đầu</button></div>
        : <div className="grid grid-cols-2 gap-x-5 gap-y-10 md:grid-cols-4 lg:grid-cols-6">{data.items.map(product => <ProductCard key={product.parent_asin} product={product} backTo={backTo} />)}</div>}
      {data && <nav className="pagination" aria-label="Phân trang khuyến nghị">
        <button disabled={page <= 1} onClick={() => setParams({ page: String(page - 1) })}>Trang trước</button>
        <span>Trang {page.toLocaleString('vi-VN')}</span>
        <button disabled={!data.has_more || page >= 1000000} onClick={() => setParams({ page: String(page + 1) })}>Trang sau</button>
      </nav>}
    </section>
  </>;
}
