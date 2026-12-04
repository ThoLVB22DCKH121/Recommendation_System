import { ArrowUpRight } from 'lucide-react';
import { Link } from 'react-router-dom';

/** Banner chung. Đầu vào: không có props. Đầu ra: ảnh minh họa AI và liên kết tới catalog. */
export function HomeBanner() {
  return <section className="home-banner" aria-labelledby="home-banner-title">
    <img className="home-banner-art" src="/images/gameshelf-banner.png" alt="" fetchPriority="high" width={2172} height={724} />
    <div className="home-banner-copy">
      <p className="home-banner-eyebrow">GAME & PHỤ KIỆN</p>
      <h1 id="home-banner-title">Khám phá thế giới<br />chơi của bạn.</h1>
      <p>Tìm game yêu thích và phụ kiện cho những trải nghiệm mới.</p>
      <Link className="home-banner-link" to="/explore">Khám phá ngay <ArrowUpRight aria-hidden="true" size={18} /></Link>
    </div>
  </section>;
}
