import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { useResource } from '../shared/useResource';
import { ApiError } from '../shared/api';
import { type ProductDetail } from './types';
import { ProductGallery } from './ProductGallery';
import { Rating } from './Rating';
import { formatPrice } from './price';
import { ChevronLeft, Store, Info, ListChecks, SlidersHorizontal } from 'lucide-react';
import './detail.css';

/**
 * Tải chi tiết sản phẩm, giữ đường dẫn quay lại và tiêu đề trình duyệt.
 * Đầu vào: parent_asin từ route, backTo từ navigation state; không có props.
 * Đầu ra: JSX trạng thái tải/lỗi hoặc nội dung thật; chỉ cho quay lại các route nội bộ đã biết.
 */
export function ProductDetailPage() {
  const { parent_asin = '' } = useParams();
  const location = useLocation();
  const proposedBack = location.state?.backTo;
  // Chỉ cho quay về các trang danh sách nội bộ, không nhận URL ngoài từ state.
  const backTo = typeof proposedBack === 'string' && (proposedBack === '/' || proposedBack.startsWith('/?') || proposedBack === '/explore' || proposedBack.startsWith('/explore?') || proposedBack === '/recommendations' || proposedBack.startsWith('/recommendations?')) ? proposedBack : '/';
  const { data, error, retry } = useResource<ProductDetail>(`/api/products/${encodeURIComponent(parent_asin)}`);
  useEffect(() => { window.scrollTo(0, 0); }, [parent_asin]);
  useEffect(() => {
    document.title = data ? `${data.title} | GameShelf` : 'Chi tiết sản phẩm | GameShelf';
    return () => { document.title = 'GameShelf — Khám phá game và phụ kiện'; };
  }, [data]);

  if (error) return <div className="status-panel" role="alert"><h1>{error instanceof ApiError && error.status === 404 ? 'Sản phẩm không tồn tại' : 'Chưa tải được sản phẩm'}</h1><p>{error.message}</p><div className="flex flex-wrap gap-3"><Link className="button" to={backTo}>Về danh sách</Link><button onClick={retry}>Thử lại</button></div></div>;
  if (!data) return <div className="status-panel" role="status">Đang tải chi tiết sản phẩm…</div>;
  return <><Link className="back-link" to={backTo}><ChevronLeft aria-hidden="true" /> Về danh sách sản phẩm</Link>
    <ProductContent key={parent_asin} data={data} />
  </>;
}

/**
 * Trình bày metadata theo nhóm, ẩn các mục không có dữ liệu.
 * Đầu vào: data là ProductDetail từ API.
 * Đầu ra: JSX gallery, thông tin chính, mô tả và thông số; trạng thái thu gọn được reset khi đổi parent_asin.
 */
function ProductContent({ data }: { data: ProductDetail }) {
  const [expanded, setExpanded] = useState(false);
  const price = formatPrice(data.price);
  // Metadata ảnh có thể thiếu URL; chọn độ phân giải tốt nhất và loại URL trùng.
  const images = [...new Set([data.image_url, ...data.images.map(image =>
    [image.hi_res, image.large, image.thumb].find(value => typeof value === 'string' && /^https?:\/\//.test(value)))
  ].filter((value): value is string => typeof value === 'string' && /^https?:\/\//.test(value)))];
  const categories = [...new Set(data.categories.filter(value => value.trim()))];
  // Bỏ nội dung trắng để không dựng các khối mô tả/đặc điểm rỗng.
  const features = data.features.filter(value => value.trim());
  const description = data.description.filter(value => value.trim()).join('\n\n');
  const longDescription = description.length > 700;
  const specs = Object.entries(data.details).filter(([, value]) => value !== null && value !== undefined && value !== '' &&
    !(Array.isArray(value) && !value.length) && !(typeof value === 'object' && Object.keys(value).length === 0));
  const summarySpecs = specs.filter(([key]) => /^(platform|brand|manufacturer|rated|operating system)$/i.test(key)).slice(0, 3);
  return <article className="product-detail">
    <div className="detail-layout">
      <ProductGallery images={images} title={data.title} />
      <div className="detail-info">
        {(categories.length > 0 || data.main_category) && <div className="detail-tags">{(categories.length ? categories : [data.main_category!]).map(category => <span key={category}>{category}</span>)}</div>}
        <h1>{data.title}</h1>
        {(data.rating_number > 0 || data.store) && <div className="detail-meta">
          {data.rating_number > 0 && <Rating value={data.average_rating} count={data.rating_number} />}
          {data.store && <p className="store-line"><Store aria-hidden="true" /><span>Cửa hàng <strong>{data.store}</strong></span></p>}
        </div>}
        {summarySpecs.length > 0 && <dl className="detail-facts">{summarySpecs.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'string' ? value : JSON.stringify(value)}</dd></div>)}</dl>}
        {features.length > 0 && <section className="detail-highlights" aria-labelledby="highlights-title">
          <h2 id="highlights-title"><ListChecks aria-hidden="true" /> Điểm nổi bật</h2>
          <ul>{features.slice(0, 4).map((feature, i) => <li key={i}>{feature}</li>)}</ul>
          {features.length > 4 && <details><summary>Xem thêm {features.length - 4} đặc điểm</summary><ul>{features.slice(4).map((feature, i) => <li key={i}>{feature}</li>)}</ul></details>}
        </section>}
        {price !== null && <div className="detail-price"><Info aria-hidden="true" /><div><p>Giá ghi nhận trong nguồn <strong>{price} USD</strong></p><p className="muted">Giá từ dữ liệu Amazon, có thể đã thay đổi.</p></div></div>}
      </div>
    </div>
    {(description || specs.length > 0) && <div className="detail-bottom">
      {description && <section className="detail-panel" aria-labelledby="description-title">
        <div className="detail-panel-heading"><span className="detail-eyebrow">Tìm hiểu thêm</span><h2 id="description-title">Về sản phẩm này</h2></div>
        <div id="product-description" className="detail-description">{longDescription && !expanded ? description.slice(0, 700).trimEnd() + '…' : description}</div>
        {longDescription && <button className="description-toggle" aria-expanded={expanded} aria-controls="product-description" onClick={() => setExpanded(value => !value)}>{expanded ? 'Thu gọn mô tả' : 'Đọc toàn bộ mô tả'}</button>}
      </section>}
      {specs.length > 0 && <section className="detail-panel" aria-labelledby="specifications-title">
        <div className="detail-panel-heading"><span className="detail-eyebrow"><SlidersHorizontal aria-hidden="true" /> Thông số</span><h2 id="specifications-title">Thông tin chi tiết</h2></div>
        <dl className="specifications">{specs.slice(0, 8).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'string' ? value : JSON.stringify(value)}</dd></div>)}</dl>
        {specs.length > 8 && <details className="more-specifications"><summary>Xem thêm {specs.length - 8} thông số</summary><dl className="specifications">{specs.slice(8).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'string' ? value : JSON.stringify(value)}</dd></div>)}</dl></details>}
      </section>}
    </div>}
  </article>;
}
