import { useDemoProfile } from '../DemoProfile';
import { useResource } from '../useResource';
import type { Product } from './api';
import { ProductCard } from './ProductCard';

interface RecommendationPage {
  items: Product[];
  strategy: 'lightgcn' | 'popular';
  reason: 'known_user' | 'guest' | 'unknown_user';
}

export function Recommendations() {
  const settings = useDemoProfile();
  return <section className="product-shelf" aria-label="Khuyến nghị">
    {settings.error ? <div role="alert"><p>Chưa tải được cấu hình khuyến nghị.</p><button onClick={settings.retry}>Thử lại</button></div>
      : settings.loading ? <p role="status">Đang tải khuyến nghị…</p>
      : <RecommendationContent userId={settings.userId} />}
  </section>;
}

function RecommendationContent({ userId }: { userId: string }) {
  const query = new URLSearchParams({ limit: '8' });
  if (userId) query.set('user_id', userId);
  const { data, error, retry } = useResource<RecommendationPage>(`/api/recommendations?${query}`);
  return <>
    <div className="shelf-heading"><div><h2>{data?.strategy === 'lightgcn' ? 'Dành cho bạn' : 'Gợi ý khám phá'}</h2>
      <p className="muted">{data?.strategy === 'lightgcn' ? 'Dựa trên lịch sử tương tác của hồ sơ demo.' : data?.reason === 'unknown_user' ? 'Chưa có lịch sử cho ID này. Khám phá sản phẩm được đánh giá nhiều.' : 'Sản phẩm Video Games được nhiều người đánh giá.'}</p>
    </div></div>
    <div aria-busy={!data && !error}>
      {error ? <div className="status-panel" role="alert"><p>Chưa tải được khuyến nghị.</p><button onClick={retry}>Thử lại khuyến nghị</button></div>
        : !data ? <p role="status">Đang tải khuyến nghị…</p>
        : !data.items.length ? <p>Chưa có sản phẩm chưa xem phù hợp trong danh mục.</p>
        : <div className="shelf-track">{data.items.map(product => <ProductCard key={product.parent_asin} product={product} backTo="/" />)}</div>}
    </div>
  </>;
}
