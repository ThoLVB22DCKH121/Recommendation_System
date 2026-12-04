import { Link } from 'react-router-dom';
import { useResource } from '../useResource';
import type { HomeFeed } from './api';
import { ProductShelfTrack } from './ProductShelfTrack';
import { CatalogHome } from './CatalogHome';
import { useDemoProfile } from '../DemoProfile';
import { HomeBanner } from './HomeBanner';

/**
 * Chờ cấu hình hồ sơ trước khi tải trang chủ phù hợp.
 * Đầu vào: Không có props; đọc context hồ sơ demo.
 * Đầu ra: JSX trạng thái tải/lỗi hoặc HomeContent theo userId hiện tại.
 */
export function HomePage() {
  const profile = useDemoProfile();
  if (profile.loading) return <p className="status-panel" role="status">Đang tải trang chủ…</p>;
  if (profile.error) return <div className="status-panel" role="alert"><p>Chưa tải được cấu hình trang chủ.</p><button onClick={profile.retry}>Thử lại</button></div>;
  return profile.userId ? <HomeContent userId={profile.userId} /> : <CatalogHome />;
}

/**
 * Hiển thị các hàng sản phẩm do API chọn.
 * Đầu vào: userId: ID hồ sơ demo đã chọn.
 * Đầu ra: JSX trang chủ cùng trạng thái tải, lỗi và thử lại.
 */
function HomeContent({ userId }: { userId: string }) {
  // HomePage chỉ dựng component này sau khi đã có hồ sơ demo.
  const query = new URLSearchParams({ user_id: userId });
  const { data, error, retry } = useResource<HomeFeed>(`/api/recommendations/home?${query}`);
  return <div className="home-page">
    <HomeBanner />
    {error && <div className="status-panel" role="alert"><p>Chưa tải được sản phẩm trang chủ.</p><button onClick={retry}>Thử lại</button></div>}
    {!data && !error && <p role="status">Đang tải sản phẩm…</p>}
    {!data && !error && <div className="shelf-track" aria-hidden="true">{[0, 1, 2, 3].map(value => <div className="skeleton" key={value} />)}</div>}
    {data?.reason === 'unknown_user' && <p className="notice">Hồ sơ chưa có trong mô hình. Hãy chọn hồ sơ demo khác để xem khuyến nghị.</p>}
    {data?.reason === 'guest' && <p className="notice">Chọn hồ sơ demo qua biểu tượng tài khoản để xem khuyến nghị.</p>}
    {data && data.reason === 'known_user' && !data.sections.length && <div className="status-panel"><p>Chưa có sản phẩm phù hợp để giới thiệu.</p><Link to="/explore">Khám phá tất cả</Link></div>}
    {data?.sections.map(section => <section className="product-shelf" key={section.id} aria-label={section.kind === 'recommendations' ? 'Khuyến nghị' : section.title}>
      <div className="shelf-heading"><div><h2>{section.title}</h2><p className="muted">{section.description}</p></div>
        <Link className="see-all" to={section.href}>{section.kind === 'recommendations' ? 'Xem thêm gợi ý' : 'Xem tất cả'}</Link></div>
      <ProductShelfTrack products={section.items} backTo="/" />
    </section>)}
  </div>;
}
