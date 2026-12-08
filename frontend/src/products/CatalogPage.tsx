import { useSearchParams } from 'react-router-dom';
import { useResource } from '../shared/useResource';
import type { ProductPage } from './types';
import { groupTitles } from './catalogGroups';
import { ProductCard } from './ProductCard';
import { SlidersHorizontal, ChevronLeft, ChevronRight, X, RotateCw } from 'lucide-react';

/**
 * Hiển thị danh mục và giữ bộ lọc, trang hiện tại trong URL.
 * Đầu vào: Không có props; đọc q, group, page từ URL.
 * Đầu ra: JSX danh sách 24 sản phẩm/trang, bộ lọc và trạng thái tải/lỗi/rỗng.
 */
export function CatalogPage() {
  const [params, setParams] = useSearchParams();
  // URL là nguồn trạng thái bộ lọc; chuẩn hóa trước khi tạo request API.
  const q = (params.get('q') ?? '').slice(0, 200).replaceAll('\0', '');
  const group = params.get('group') ?? '';
  const requestedPage = Number(params.get('page') ?? 1);
  const page = Number.isInteger(requestedPage) && requestedPage >= 1 && requestedPage <= 1000000 ? requestedPage : 1;
  const query = new URLSearchParams({ page: String(page), page_size: '24' });
  if (q) query.set('q', q);
  if (group) query.set('group', group);
  const { data, error, retry } = useResource<ProductPage>(`/api/products?${query}`);
  const backTo = `/explore${params.size ? `?${params}` : ''}`;

  /**
   * Cập nhật bộ lọc hoặc trang của danh mục.
   * Đầu vào: values: các giá trị q/group/page cần thay đổi; giá trị rỗng để bỏ bộ lọc.
   * Đầu ra: void; cập nhật URL, xóa page cũ khi đổi bộ lọc.
   */
  function update(values: { q?: string; group?: string; page?: number }) {
    // Lấy URL mới nhất khi người dùng tìm kiếm rồi đổi bộ lọc liên tiếp.
    const next = new URLSearchParams(window.location.search);
    next.delete('category');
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
        <select value={group} onChange={event => update({ group: event.target.value })}>
          <option value="">Tất cả danh mục</option>
          {Object.entries(groupTitles).map(([value, title]) => <option key={value} value={value}>{title}</option>)}
        </select>
      </label>
    </div>
    {(q || group) && <div className="active-filters" aria-label="Bộ lọc đang áp dụng">
      {group && <button onClick={() => update({ group: '' })} aria-label="Bỏ nhóm sản phẩm">{groupTitles[group] || group}<X aria-hidden="true" /></button>}
      {q && <button onClick={() => update({ q: '' })} aria-label={`Bỏ từ khóa ${q}`}>{q}<X aria-hidden="true" /></button>}
    </div>}
    <section aria-labelledby="catalog-title" aria-busy={!data && !error}>
      <div className="section-heading flex flex-wrap items-end justify-between gap-4">
        <div><h2 id="catalog-title">{q ? `Kết quả cho “${q}”` : groupTitles[group] || 'Danh sách sản phẩm'}</h2></div>
        <p role="status">{data ? `${data.total.toLocaleString('vi-VN')} sản phẩm` : error ? '' : 'Đang tải sản phẩm…'}</p>
      </div>
      {error ? <div className="status-panel" role="alert"><h3>Không thể tải sản phẩm</h3><p>{error.message}</p><button onClick={retry}><RotateCw aria-hidden="true" /> Thử lại</button></div>
        : !data ? <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-5" aria-hidden="true">{Array.from({ length: 8 }, (_, i) => <div className="skeleton" key={i} />)}</div>
        : !data.items.length ? <div className="status-panel"><h3>{data.total ? 'Trang này không có sản phẩm' : 'Chưa tìm thấy sản phẩm phù hợp'}</h3><p>Thử từ khóa khác hoặc bỏ bộ lọc danh mục.</p><button onClick={() => setParams({})}>Xem tất cả sản phẩm</button></div>
        : <>
          <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-5">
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
