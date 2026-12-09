import { useState } from 'react';
import { BadgeCheck, ChevronLeft, ChevronRight, MessageSquare, Star, ThumbsUp, UserRound } from 'lucide-react';
import type { Product, ReviewPage } from './types';
import { Rating } from './Rating';
import { useResource } from '../shared/useResource';

/** Đầu vào: sản phẩm hiện tại. Đầu ra: tổng quan metadata và review thật theo parent_asin, lọc sao/phân trang. */
export function ProductReviews({ product }: { product: Product }) {
  const [stars, setStars] = useState(0);
  const [page, setPage] = useState(1);
  const query = new URLSearchParams({ page: String(page), page_size: '5' });
  if (stars) query.set('rating', String(stars));
  const { data, error, retry } = useResource<ReviewPage>(`/api/products/${encodeURIComponent(product.parent_asin)}/reviews?${query}`);
  /** Đầu vào: số sao hoặc 0 để xem tất cả. Đầu ra: cập nhật bộ lọc, trở về trang đầu. */
  function filter(value: number) { setStars(value); setPage(1); }
  return <section id="product-reviews" className="product-reviews" aria-labelledby="reviews-title">
    <div className="reviews-heading"><div><span className="detail-eyebrow"><MessageSquare aria-hidden="true" /> Góc nhìn người dùng</span><h2 id="reviews-title">Đánh giá sản phẩm</h2></div><span className="muted">Mới nhất trước</span></div>
    <div className="reviews-layout">
      <aside className="review-summary" aria-label="Tổng quan đánh giá từ Amazon">
        {product.rating_number > 0 ? <><div className="review-score"><strong>{product.average_rating.toLocaleString('vi-VN')}</strong><span>/ 5</span></div><Rating value={product.average_rating} /><p>{product.rating_number.toLocaleString('vi-VN')} đánh giá trong dữ liệu Amazon</p></>
          : <><MessageSquare aria-hidden="true" /><h3>Chưa có đánh giá trong nguồn</h3><p>Sản phẩm chưa có số liệu đánh giá được ghi nhận.</p></>}
        <p className="review-source-note">Điểm tổng quan lấy từ metadata Amazon. Số nhận xét đã nhập vào hệ thống có thể khác tổng số đánh giá trong nguồn.</p>
      </aside>
      <div className="review-content" aria-busy={!data && !error}>
        <div className="review-filters" role="group" aria-label="Lọc đánh giá theo số sao">{[0, 5, 4, 3, 2, 1].map(value => <button key={value} aria-pressed={stars === value} onClick={() => filter(value)}>{value ? <>{value} <Star aria-hidden="true" /><span className="sr-only"> sao</span></> : 'Tất cả'}</button>)}</div>
        <p className="review-result-count" role="status">{data ? `${data.total.toLocaleString('vi-VN')} nhận xét${stars ? ` · ${stars} sao` : ''}` : error ? '' : 'Đang tải đánh giá…'}</p>
        {error ? <div className="review-empty" role="alert"><p>Chưa tải được đánh giá sản phẩm.</p><button onClick={retry}>Thử lại đánh giá</button></div>
          : data && (data.items.length ? <div className="review-list">{data.items.map(review => <article className="review-card" key={review.review_id}>
            <div className="review-author"><span className="review-avatar"><UserRound aria-hidden="true" /></span><div><strong title={review.user_id}>Người dùng {review.user_id.slice(0, 8)}{review.user_id.length > 8 ? '…' : ''}</strong><time dateTime={review.reviewed_at}>{new Date(review.reviewed_at).toLocaleDateString('vi-VN')}</time></div></div>
            <div className="review-rating"><Rating value={review.rating} />{review.verified_purchase && <span className="review-verified"><BadgeCheck aria-hidden="true" /> Đã mua hàng</span>}</div>
            {review.title && <h3>{review.title}</h3>}
            {review.text ? review.text.length > 600 ? <details className="review-full-text"><summary>{review.text.slice(0, 600)}… <span>Đọc đầy đủ</span></summary><p>{review.text}</p></details> : <p className="review-text">{review.text}</p> : <p className="muted">Người dùng chỉ chấm sao, không để lại nội dung.</p>}
            {review.helpful_vote > 0 && <p className="review-helpful"><ThumbsUp aria-hidden="true" /> {review.helpful_vote.toLocaleString('vi-VN')} người thấy hữu ích</p>}
          </article>)}</div> : <div className="review-empty"><MessageSquare aria-hidden="true" /><p>{stars ? `Chưa có nhận xét ${stars} sao.` : 'Chưa có nhận xét cho sản phẩm này.'}</p>{stars > 0 && <button onClick={() => filter(0)}>Xem tất cả đánh giá</button>}</div>)}
        {data && data.total_pages > 1 && <nav className="pagination" aria-label="Phân trang đánh giá"><button disabled={page <= 1} onClick={() => setPage(value => value - 1)}><ChevronLeft aria-hidden="true" /> Đánh giá trước</button><span>Trang {page} / {data.total_pages}</span><button disabled={page >= data.total_pages} onClick={() => setPage(value => value + 1)}>Đánh giá sau <ChevronRight aria-hidden="true" /></button></nav>}
      </div>
    </div>
  </section>;
}
