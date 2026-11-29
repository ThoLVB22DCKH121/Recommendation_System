import { Link } from 'react-router-dom';
import { useEffect, useState } from 'react';
import { useResource } from '../useResource';
import type { HomeFeed } from './api';
import { ProductImage } from './ProductImage';
import { Rating } from './Rating';
import { ProductCard } from './ProductCard';
import { useDemoProfile } from '../DemoProfile';

/**
 * Chờ cấu hình hồ sơ trước khi tải trang chủ phù hợp.
 * Đầu vào: Không có props; đọc context hồ sơ demo.
 * Đầu ra: JSX trạng thái tải/lỗi hoặc HomeContent theo userId hiện tại.
 */
export function HomePage() {
  const profile = useDemoProfile();
  if (profile.loading) return <p className="status-panel" role="status">Đang tải trang chủ…</p>;
  if (profile.error) return <div className="status-panel" role="alert"><p>Chưa tải được cấu hình trang chủ.</p><button onClick={profile.retry}>Thử lại</button></div>;
  return <HomeContent userId={profile.userId} />;
}

/**
 * Hiển thị banner tự chuyển và các hàng sản phẩm do API chọn.
 * Đầu vào: userId: ID demo, chuỗi rỗng cho khách.
 * Đầu ra: JSX trang chủ; banner chuyển mỗi 6 giây, tạm ngưng khi hover/focus/tab ẩn hoặc giảm chuyển động.
 */
function HomeContent({ userId }: { userId: string }) {
  const query = userId ? `?${new URLSearchParams({ user_id: userId })}` : '';
  const { data, error, retry } = useResource<HomeFeed>(`/api/recommendations/home${query}`);
  const featuredItems = data?.featured ?? [];
  const [index, setIndex] = useState(0);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [hidden, setHidden] = useState(document.hidden);
  const [reducedMotion, setReducedMotion] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches);
  const count = featuredItems.length;
  useEffect(() => {
    const media = matchMedia('(prefers-reduced-motion: reduce)');
    // Đầu vào: sự kiện đổi tùy chọn hệ thống; đầu ra: void, đồng bộ trạng thái giảm chuyển động.
    const motion = () => setReducedMotion(media.matches);
    // Đầu vào: sự kiện ẩn/hiện tab; đầu ra: void, cập nhật hidden để dừng hoặc chạy banner.
    const visibility = () => setHidden(document.hidden);
    media.addEventListener('change', motion);
    document.addEventListener('visibilitychange', visibility);
    return () => { media.removeEventListener('change', motion); document.removeEventListener('visibilitychange', visibility); };
  }, []);
  useEffect(() => {
    if (count < 2 || hovered || focused || hidden || reducedMotion) return;
    const timer = window.setInterval(() => setIndex(value => (value + 1) % count), 6000);
    return () => clearInterval(timer);
  }, [count, hovered, focused, hidden, reducedMotion]);
  const featured = featuredItems[index % (count || 1)];
  return <div className="home-page">
    <h1 className="home-title">Trang chủ</h1>
    <section className="store-feature" aria-label="Sản phẩm nổi bật" aria-roledescription="carousel" aria-busy={!data && !error}
      onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}
      onFocusCapture={() => setFocused(true)} onBlurCapture={event => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}>
      {featured?.banner_image_url && <img key={`background-${featured.parent_asin}`} className="feature-background"
        src={featured.banner_image_url} alt="" aria-hidden="true" onError={event => { event.currentTarget.style.visibility = 'hidden'; }} />}
      <div className="feature-copy" key={`copy-${featured?.parent_asin ?? 'loading'}`}><p className="feature-category">Game được đánh giá cao</p>
        <h2>{featured ? featured.title : 'Tìm cảm hứng cho lần chơi tiếp theo.'}</h2>
        {featured ? <Rating value={featured.average_rating} count={featured.rating_number} /> : <p>Khám phá game và phụ kiện trong danh mục.</p>}
        {error && <p role="alert">Chưa tải được sản phẩm nổi bật. <button className="text-button" onClick={retry}>Thử lại</button></p>}
        {!data && !error && <p role="status">Đang tải sản phẩm…</p>}
        <Link className="button primary" state={{ backTo: '/' }} to={featured ? `/products/${encodeURIComponent(featured.parent_asin)}` : '/explore'}>{featured ? 'Xem sản phẩm' : 'Khám phá danh mục'}</Link>
      </div>
      {featured && <Link key={featured.parent_asin} className="feature-art" aria-label={`Xem ${featured.title}`} state={{ backTo: '/' }} to={`/products/${encodeURIComponent(featured.parent_asin)}`}><ProductImage src={featured.image_url} title={featured.title} eager /></Link>}

    </section>
    {!data && !error && <div className="shelf-track" aria-hidden="true">{[0, 1, 2, 3].map(value => <div className="skeleton" key={value} />)}</div>}
    {data?.reason === 'unknown_user' && <p className="notice">Hồ sơ chưa có trong mô hình. Bạn đang xem các danh mục được đánh giá tốt.</p>}
    {data && !data.sections.length && <div className="status-panel"><p>Chưa có sản phẩm phù hợp để giới thiệu.</p><Link to="/explore">Khám phá tất cả</Link></div>}
    {data?.sections.map(section => <section className="product-shelf" key={section.id} aria-label={section.kind === 'recommendations' ? 'Khuyến nghị' : section.title}>
      <div className="shelf-heading"><div><h2>{section.title}</h2><p className="muted">{section.description}</p></div>
        <Link className="see-all" to={section.href}>{section.kind === 'recommendations' ? 'Xem thêm gợi ý' : 'Xem tất cả'}</Link></div>
      <div className="shelf-track">{section.items.map(product => <ProductCard key={product.parent_asin} product={product} backTo="/" />)}</div>
    </section>)}
  </div>;
}
