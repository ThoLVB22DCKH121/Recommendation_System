import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { useResource } from '../useResource';
import { ApiError, type ProductDetail } from './api';
import { ProductImage } from './ProductImage';
import { Rating } from './Rating';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faChevronLeft, faStore, faCircleInfo } from '@fortawesome/free-solid-svg-icons';

export function ProductDetailPage() {
  const { asin = '' } = useParams();
  const location = useLocation();
  const proposedBack = location.state?.backTo;
  const backTo = typeof proposedBack === 'string' && (proposedBack === '/' || proposedBack.startsWith('/?') || proposedBack === '/explore' || proposedBack.startsWith('/explore?')) ? proposedBack : '/';
  const { data, error, retry } = useResource<ProductDetail>(`/api/products/${encodeURIComponent(asin)}`);
  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  useEffect(() => { setSelectedImage(null); window.scrollTo(0, 0); }, [asin]);
  useEffect(() => {
    document.title = data ? `${data.title} | GameShelf` : 'Chi tiết sản phẩm | GameShelf';
    return () => { document.title = 'GameShelf — Khám phá game và phụ kiện'; };
  }, [data]);

  if (error) return <div className="status-panel" role="alert"><h1>{error instanceof ApiError && error.status === 404 ? 'Sản phẩm không tồn tại' : 'Chưa tải được sản phẩm'}</h1><p>{error.message}</p><div className="flex flex-wrap gap-3"><Link className="button" to={backTo}>Về danh sách</Link><button onClick={retry}>Thử lại</button></div></div>;
  if (!data) return <div className="status-panel" role="status">Đang tải chi tiết sản phẩm…</div>;
  const images = [...new Set([data.image_url, ...data.images.map(image => image.hi_res || image.large || image.thumb)].filter((value): value is string => typeof value === 'string' && /^https?:\/\//.test(value)))];
  return <>
    <Link className="back-link" to={backTo}><FontAwesomeIcon icon={faChevronLeft} aria-hidden="true" /> Về danh sách sản phẩm</Link>
    <div className="detail-layout">
      <div className="gallery">
        <ProductImage src={selectedImage || data.image_url} title={data.title} eager />
        {images.length > 1 && <div className="thumbnails" aria-label="Ảnh sản phẩm">{images.map((src, i) => <button key={src} aria-label={`Xem ảnh ${i + 1}`} aria-pressed={(selectedImage || data.image_url) === src} onClick={() => setSelectedImage(src)}><ProductImage src={src} title={`Ảnh ${i + 1} của ${data.title}`} /></button>)}</div>}
      </div>
      <div className="detail-info">
        <h1>{data.title}</h1>
        <p className="muted">{data.categories.join(' / ') || data.main_category || 'Chưa phân loại'}</p>
        <Rating value={data.average_rating} count={data.rating_number} />
        {data.store && <p className="store-line"><FontAwesomeIcon icon={faStore} aria-hidden="true" /> Cửa hàng: <strong>{data.store}</strong></p>}
        <div className="price-note"><h2><FontAwesomeIcon icon={faCircleInfo} aria-hidden="true" /> Thông tin giá</h2><p>{data.price === null ? 'Chưa có thông tin giá.' : `Giá ghi nhận trong nguồn: ${data.price}`}</p>{data.price !== null && <p className="muted text-sm">Nguồn chưa xác định đơn vị tiền tệ. Đây không phải giá bán hiện tại.</p>}</div>
        {data.features.length > 0 && <section><h2>Đặc điểm nổi bật</h2><ul className="feature-list">{data.features.map((feature, i) => <li key={i}>{feature}</li>)}</ul></section>}
      </div>
    </div>
    <section className="detail-section"><h2>Mô tả sản phẩm</h2>{data.description.length ? data.description.map((paragraph, i) => <p key={i}>{paragraph}</p>) : <p className="muted">Chưa có mô tả cho sản phẩm này.</p>}</section>
    {Object.keys(data.details).length > 0 && <section className="detail-section"><h2>Thông tin chi tiết</h2><dl className="specifications">{Object.entries(data.details).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'string' ? value : JSON.stringify(value)}</dd></div>)}</dl></section>}
  </>;
}
