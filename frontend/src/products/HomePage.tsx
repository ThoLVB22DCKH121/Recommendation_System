import { Link } from 'react-router-dom';
import { useEffect, useState } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faChevronRight } from '@fortawesome/free-solid-svg-icons';
import { useResource } from '../useResource';
import type { ProductPage } from './api';
import { ProductCard } from './ProductCard';
import { ProductImage } from './ProductImage';
import { Rating } from './Rating';
import { Recommendations } from './Recommendations';

function ProductShelf({ title, category }: { title: string; category?: string }) {
  const query = new URLSearchParams({ page: '1', page_size: '8' });
  if (category) query.set('category', category);
  const { data, error, retry } = useResource<ProductPage>(`/api/products?${query}`);
  const destination = category ? `/explore?${new URLSearchParams({ category })}` : '/explore';
  return <section className="product-shelf" aria-label={title} aria-busy={!data && !error}>
    <div className="shelf-heading"><div><h2>{title}</h2><p className="muted">Xếp theo số lượt đánh giá.</p></div><Link className="see-all" to={destination}>Xem tất cả <FontAwesomeIcon icon={faChevronRight} aria-hidden="true" /></Link></div>
    {error ? <div className="status-panel" role="alert"><p>Không thể tải sản phẩm.</p><button onClick={retry}>Thử lại</button></div>
      : !data ? <p role="status">Đang tải sản phẩm…</p>
      : !data.items.length ? <p>Chưa có sản phẩm trong nhóm này.</p>
      : <div className="shelf-track">{data.items.map(product => <ProductCard key={product.parent_asin} product={product} backTo="/" />)}</div>}
  </section>;
}

export function HomePage() {
  const { data, error, retry } = useResource<ProductPage>('/api/products?page=1&page_size=8&category=Video+Games');
  const [index, setIndex] = useState(0);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [hidden, setHidden] = useState(document.hidden);
  const [reducedMotion, setReducedMotion] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches);
  const count = data?.items.length ?? 0;
  useEffect(() => {
    const media = matchMedia('(prefers-reduced-motion: reduce)');
    const motion = () => setReducedMotion(media.matches);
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
  const featured = data?.items[index % (count || 1)];
  return <div className="home-page">
    <h1 className="home-title">Trang chủ</h1>
    <section className="store-feature" aria-label="Sản phẩm nổi bật" aria-roledescription="carousel" aria-busy={!data && !error}
      onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}
      onFocusCapture={() => setFocused(true)} onBlurCapture={event => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}>
      <div className="feature-copy"><p className="feature-category">Sản phẩm phổ biến</p>
        <h2>{featured ? featured.title : 'Tìm cảm hứng cho lần chơi tiếp theo.'}</h2>
        {featured ? <Rating value={featured.average_rating} count={featured.rating_number} /> : <p>Khám phá game và phụ kiện trong danh mục.</p>}
        {error && <p role="alert">Chưa tải được sản phẩm nổi bật. <button className="text-button" onClick={retry}>Thử lại</button></p>}
        {!data && !error && <p role="status">Đang tải sản phẩm…</p>}
        <Link className="button primary" state={{ backTo: '/' }} to={featured ? `/products/${encodeURIComponent(featured.parent_asin)}` : '/explore'}>{featured ? 'Xem sản phẩm' : 'Khám phá danh mục'}</Link>
      </div>
      {featured && <Link className="feature-art" aria-label={`Xem ${featured.title}`} state={{ backTo: '/' }} to={`/products/${encodeURIComponent(featured.parent_asin)}`}><ProductImage src={featured.image_url} title={featured.title} eager /></Link>}

    </section>
    <Recommendations />
    <ProductShelf title="Được đánh giá nhiều" />
    <ProductShelf title="Khám phá Video Games" category="Video Games" />
  </div>;
}
