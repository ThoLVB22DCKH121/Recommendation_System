import { useDemoProfile } from '../DemoProfile';
import { useState } from 'react';
import { useResource } from '../useResource';
import type { Product } from './api';
import { ProductCard } from './ProductCard';

interface RecommendationPage {
  items: Product[];
  strategy: 'lightgcn' | 'gru4rec' | 'popular';
  reason: 'known_user' | 'guest' | 'unknown_user';
  history_length?: number | null;
  seen_policy?: string;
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
  const [model, setModel] = useState(() => {
    try { return sessionStorage.getItem('gameshelf-model') === 'gru4rec' ? 'gru4rec' : 'lightgcn'; }
    catch { return 'lightgcn'; }
  });
  const [limit, setLimit] = useState(8);
  const { data: available } = useResource<{ models: { id: string; name: string }[] }>('/api/recommendations/models');
  const modelOptions = available?.models ?? [{ id: 'lightgcn', name: 'LightGCN' }, { id: 'gru4rec', name: 'GRU4Rec-style' }];
  const query = new URLSearchParams({ limit: String(limit), model });
  if (userId) query.set('user_id', userId);
  const { data, error, retry } = useResource<RecommendationPage>(`/api/recommendations?${query}`);
  return <>
    <div className="shelf-heading recommendation-heading"><div><h2>{data?.strategy === 'lightgcn' || data?.strategy === 'gru4rec' ? 'Dành cho bạn' : 'Gợi ý khám phá'}</h2>
      <p className="muted">{data?.strategy === 'gru4rec'
        ? `GRU4Rec đọc ${data.history_length ?? ''} tương tác gần nhất trong tập train, từ cũ đến mới.`
        : data?.strategy === 'lightgcn' ? 'Dựa trên lịch sử tương tác của hồ sơ demo.' : data?.reason === 'unknown_user' ? 'Chưa có lịch sử cho ID này. Khám phá sản phẩm được đánh giá nhiều.' : 'Sản phẩm Video Games được nhiều người đánh giá.'}</p>
      {data?.strategy === 'gru4rec' && <p className="muted recommendation-policy">Có thể gợi ý lại sản phẩm đã tương tác, theo giao thức GRU hiện tại.</p>}
    </div><div className="recommendation-controls">
      <label>Mô hình gợi ý<select value={model} onChange={event => {
        setModel(event.target.value);
        try { sessionStorage.setItem('gameshelf-model', event.target.value); } catch { /* Session still works. */ }
      }}>{modelOptions.map(option => <option key={option.id} value={option.id}>{option.name}</option>)}</select></label>
      <label>Số gợi ý<select value={limit} onChange={event => setLimit(Number(event.target.value))}>
        {[1, 5, 8, 10, 20].map(value => <option key={value} value={value}>{value}</option>)}
      </select></label>
    </div></div>
    <div aria-busy={!data && !error}>
      {error ? <div className="status-panel" role="alert"><p>Chưa tải được khuyến nghị.</p><button onClick={retry}>Thử lại khuyến nghị</button></div>
        : !data ? <p role="status">Đang tải khuyến nghị…</p>
        : !data.items.length ? <p>Chưa có sản phẩm phù hợp trong danh mục hiển thị.</p>
        : <div className="shelf-track">{data.items.map(product => <ProductCard key={product.parent_asin} product={product} backTo="/" />)}</div>}
    </div>
  </>;
}
