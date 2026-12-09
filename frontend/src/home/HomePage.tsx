import { Link } from 'react-router-dom';
import { useResource } from '../shared/useResource';
import type { RecommendationPage } from '../recommendations/types';
import { ProductShelfTrack } from '../products/ProductShelfTrack';
import { CatalogHome } from './CatalogHome';
import { useDemoProfile } from '../session/DemoProfile';
import { HomeBanner } from './HomeBanner';

/**
 * Chờ cấu hình hồ sơ trước khi tải trang chủ phù hợp.
 * Đầu vào: Không có props; đọc context hồ sơ demo.
 * Đầu ra: JSX banner, khuyến nghị khi có hồ sơ và các hàng danh mục luôn hiển thị.
 */
export function HomePage() {
  const profile = useDemoProfile();
  if (profile.loading) return <p className="status-panel" role="status">Đang tải trang chủ…</p>;
  if (profile.error) return <div className="status-panel" role="alert"><p>Chưa tải được cấu hình trang chủ.</p><button onClick={profile.retry}>Thử lại</button></div>;
  return <div className="home-page">
    <HomeBanner />
    {profile.userId && <HomeContent userId={profile.userId} />}
    <CatalogHome />
  </div>;
}

/**
 * Hiển thị các hàng sản phẩm do API chọn.
 * Đầu vào: userId: ID hồ sơ demo đã chọn.
 * Đầu ra: JSX trang chủ cùng trạng thái tải, lỗi và thử lại.
 */
function HomeContent({ userId }: { userId: string }) {
  // HomePage chỉ dựng component này sau khi đã có hồ sơ demo.
  const query = new URLSearchParams({ user_id: userId, limit: '8', page: '1' });
  const { data, error, retry } = useResource<RecommendationPage>(`/api/recommendations?${query}`);
  return <>
    {error && <div className="status-panel" role="alert"><p>Chưa tải được sản phẩm trang chủ.</p><button onClick={retry}>Thử lại</button></div>}
    {!data && !error && <p role="status">Đang tải sản phẩm…</p>}
    {!data && !error && <div className="shelf-track" aria-hidden="true">{[0, 1, 2, 3].map(value => <div className="skeleton" key={value} />)}</div>}
    {data?.reason === 'unknown_user' && <p className="notice">Hồ sơ chưa có trong mô hình. Hãy chọn hồ sơ demo khác để xem khuyến nghị.</p>}
    {data?.reason === 'guest' && <p className="notice">Đăng nhập bằng hồ sơ demo để xem khuyến nghị.</p>}
    {data && data.reason === 'known_user' && !data.items.length && <div className="status-panel"><p>Chưa có sản phẩm phù hợp để giới thiệu.</p><Link to="/explore">Khám phá tất cả</Link></div>}
    {!!data?.items.length && <section className="product-shelf" aria-label="Khuyến nghị">
      <div className="shelf-heading"><div><h2>Dành cho bạn</h2><p className="muted">Dựa trên lịch sử tương tác của hồ sơ demo.</p></div>
        <Link className="see-all" to="/recommendations">Xem thêm gợi ý</Link></div>
      <ProductShelfTrack products={data.items} backTo="/" />
    </section>}
  </>;
}
