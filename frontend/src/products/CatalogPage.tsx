import { useSearchParams } from 'react-router-dom';
import { useResource } from '../useResource';
import type { ProductPage } from './api';
import { groupTitles } from './api';
import { ProductCard } from './ProductCard';
import { SlidersHorizontal, ChevronLeft, ChevronRight, X, RotateCw } from 'lucide-react';

/**
 * Hiển thị danh mục và giữ bộ lọc, trang hiện tại trong URL.
 * Đầu vào: Không có props; đọc q, category, group, page từ URL.
 * Đầu ra: JSX danh sách 24 sản phẩm/trang, bộ lọc và trạng thái tải/lỗi/rỗng.
 */
export function CatalogPage() {
  const [params, setParams] = useSearchParams();
  const q = (params.get('q') ?? '').slice(0, 200).replaceAll('\0', '');
  const category = (params.get('category') ?? '').slice(0, 200).replaceAll('\0', '');
  const group = params.get('group') ?? '';
  const requestedPage = Number(params.get('page') ?? 1);
  const page = Number.isInteger(requestedPage) && requestedPage >= 1 && requestedPage <= 1000000 ? requestedPage : 1;
  const query = new URLSearchParams({ page: String(page), page_size: '24' });
  if (q) query.set('q', q);
  if (category) query.set('category', category);
  if (group) query.set('group', group);
  const { data, error, retry } = useResource<ProductPage>(`/api/products?${query}`);
  const categories = useResource<string[]>('/api/products/categories');
  const backTo = `/explore${params.size ? `?${params}` : ''}`;

  /**
   * Cập nhật bộ lọc hoặc trang của danh mục.
   * Đầu vào: values: các giá trị q/category/group/page cần thay đổi; giá trị rỗng để bỏ bộ lọc.
   * Đầu ra: void; cập nhật URL, xóa page cũ khi đổi bộ lọc.
   */
  function update(values: { q?: string; category?: string; group?: string; page?: number }) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(values)) {
      if (value) next.set(key, String(value)); else next.delete(key);
    }
    if (!values.page) next.delete('page');
    setParams(next);
  }


  return <>
    <header className="intro">
      <h1>Khám phá game và phụ kiện.</h1>
      <p>Tìm sản phẩm, xem phiên bản và đánh giá trước khi lựa chọn.</p>
    </header>
    <div className="catalog-filters">
      <label><span><SlidersHorizontal aria-hidden="true" /> Danh mục</span>
        <select value={category} onChange={event => update({ category: event.target.value })} disabled={!categories.data}>
          <option value="">Tất cả danh mục</option>
          {category && !categories.data?.includes(category) && <option value={category}>{category}</option>}
          {categories.data?.map(value => <option key={value}>{value}</option>)}
        </select>
      </label>
    </div>
    {(q || category || group) && <div className="active-filters" aria-label="Bộ lọc đang áp dụng">
      {group && <button onClick={() => update({ group: '' })} aria-label="Bỏ nhóm sản phẩm">{groupTitles[group] || group}<X aria-hidden="true" /></button>}
      {q && <button onClick={() => update({ q: '' })} aria-label={`Bỏ từ khóa ${q}`}>{q}<X aria-hidden="true" /></button>}
      {category && <button onClick={() => update({ category: '' })} aria-label={`Bỏ danh mục ${category}`}>{category}<X aria-hidden="true" /></button>}
    </div>}
    {categories.error && <p className="notice">Chưa tải được danh mục. <button className="text-button" onClick={categories.retry}>Thử lại danh mục</button></p>}
    <section aria-labelledby="catalog-title" aria-busy={!data && !error}>
      <div className="section-heading flex flex-wrap items-end justify-between gap-4">
        <div><h2 id="catalog-title">{q ? `Kết quả cho “${q}”` : groupTitles[group] || category || 'Được nhiều người đánh giá'}</h2>
          <p className="muted">{group ? 'Điểm đánh giá có cân nhắc số lượt đánh giá.' : 'Số lượt đánh giá từ cao đến thấp.'}</p></div>
        <p role="status">{data ? `${data.total.toLocaleString('vi-VN')} sản phẩm` : error ? '' : 'Đang tải sản phẩm…'}</p>
      </div>
      {error ? <div className="status-panel" role="alert"><h3>Không thể tải sản phẩm</h3><p>{error.message}</p><button onClick={retry}><RotateCw aria-hidden="true" /> Thử lại</button></div>
        : !data ? <div className="grid grid-cols-2 gap-6 lg:grid-cols-4" aria-hidden="true">{Array.from({ length: 8 }, (_, i) => <div className="skeleton" key={i} />)}</div>
        : !data.items.length ? <div className="status-panel"><h3>{data.total ? 'Trang này không có sản phẩm' : 'Chưa tìm thấy sản phẩm phù hợp'}</h3><p>Thử từ khóa khác hoặc bỏ bộ lọc danh mục.</p><button onClick={() => setParams({})}>Xem tất cả sản phẩm</button></div>
        : <>
          <div className="grid grid-cols-2 gap-x-5 gap-y-10 lg:grid-cols-4">
            {data.items.map(product => <ProductCard key={product.parent_asin} product={product} backTo={backTo} />)}
          </div>
          <nav className="pagination" aria-label="Phân trang">
            <button disabled={page <= 1} onClick={() => update({ page: page - 1 })}><ChevronLeft aria-hidden="true" /> Trang trước</button>
            <span>Trang {page.toLocaleString('vi-VN')} / {data.total_pages.toLocaleString('vi-VN')}</span>
            <button disabled={page >= data.total_pages} onClick={() => update({ page: page + 1 })}>Trang sau <ChevronRight aria-hidden="true" /></button>
          </nav>
        </>}
    </section>
  </>;
}
