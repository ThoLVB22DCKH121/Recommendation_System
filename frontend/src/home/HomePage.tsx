import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useResource } from '../shared/useResource';
import { modelLabels, parseRecommendationModel, type RecommendationModel, type RecommendationPage } from '../recommendations/types';
import { ProductShelfTrack } from '../products/ProductShelfTrack';
import { CatalogHome } from './CatalogHome';
import { useDemoProfile } from '../session/DemoProfile';
import { HomeBanner } from './HomeBanner';
import { InteractionHistoryShelf } from '../recommendations/InteractionHistoryShelf';

/**
 * Chờ cấu hình hồ sơ trước khi tải trang chủ phù hợp.
 * Đầu vào: Không có props; đọc context hồ sơ demo.
 * Đầu ra: JSX banner, khuyến nghị khi có hồ sơ và các hàng danh mục luôn hiển thị.
 */
export function HomePage() {
  const profile = useDemoProfile();
  if (profile.loading) return <p className="status-panel" role="status">Đang tải trang chủ…</p>;
  if (profile.error) return <div className="status-panel" role="alert"><p>Chưa tải được cấu hình trang chủ.</p><button onClick={profile.retry}>Thử lại</button></div>;
  return <div className="home-page">
    <HomeBanner />
    {profile.userId && <><HomeContent userId={profile.userId} /><InteractionHistoryShelf userId={profile.userId} /></>}
    <CatalogHome />
  </div>;
}

/**
 * Hiển thị các hàng sản phẩm do API chọn.
 * Đầu vào: userId: ID hồ sơ demo đã chọn.
 * Đầu ra: JSX trang chủ cùng trạng thái tải, lỗi và thử lại.
 */
function HomeContent({ userId }: { userId: string }) {
  const [model, setModel] = useState<RecommendationModel>(() => {
    try { return parseRecommendationModel(sessionStorage.getItem('gameshelf-recommendation-model')); }
    catch { return 'lightgcn'; }
  });
  /** Đầu vào: mô hình được chọn. Đầu ra: đổi hàng khuyến nghị và nhớ lựa chọn trong tab. */
  function selectModel(value: RecommendationModel) {
    setModel(value);
    try { sessionStorage.setItem('gameshelf-recommendation-model', value); }
    catch { /* Vẫn đổi mô hình bằng state khi trình duyệt chặn lưu trữ. */ }
  }
  // HomePage chỉ dựng component này sau khi đã có hồ sơ demo.
  const query = new URLSearchParams({ user_id: userId, model, limit: '8', page: '1' });
  const { data, error, retry } = useResource<RecommendationPage>(`/api/recommendations?${query}`);
  return <section className="product-shelf recommendation-shelf" aria-label="Khuyến nghị" aria-busy={!data && !error}>
    <div className="shelf-heading">
      <div><h2>Dành cho bạn</h2><p className="muted">Dựa trên lịch sử tương tác của hồ sơ demo.</p></div>
      <div className="recommendation-controls">
        <div className="model-switch" role="group" aria-label="Mô hình khuyến nghị">
          {(Object.keys(modelLabels) as RecommendationModel[]).map(value => <button type="button" key={value}
            aria-pressed={model === value} onClick={() => selectModel(value)}>{modelLabels[value]}</button>)}
        </div>
        <Link className="see-all" to={model === 'lightgcn' ? '/recommendations' : `/recommendations?model=${model}`}>Xem thêm gợi ý</Link>
      </div>
    </div>
    {error ? <div className="status-panel" role="alert"><p>Chưa tải được khuyến nghị từ {modelLabels[model]}.</p><button onClick={retry}>Thử lại</button></div>
      : !data ? <p role="status">Đang tải gợi ý từ {modelLabels[model]}…</p>
      : !data.items.length ? <div className="status-panel"><p>{data.reason === 'unknown_user' ? 'Hồ sơ chưa có trong mô hình. Hãy chọn hồ sơ demo khác để xem khuyến nghị.' : 'Chưa có sản phẩm phù hợp để giới thiệu.'}</p><Link to="/explore">Khám phá tất cả</Link></div>
      : <ProductShelfTrack key={`${userId}:${model}`} products={data.items} backTo="/" />}
  </section>;
}
