import { ArrowRight, Gamepad2 } from 'lucide-react';
import { Link } from 'react-router-dom';

/** Đầu vào: không có props. Đầu ra: banner khám phá catalog với một liên kết chính trên nền xanh sáng. */
export function HomeBanner() {
  return <section className="home-banner" aria-labelledby="home-banner-title">
    <div className="home-banner-copy">
      <p className="home-banner-eyebrow"><Gamepad2 aria-hidden="true" /> GAME & PHỤ KIỆN</p>
      <h1 id="home-banner-title">Khám phá thế giới<br /><span>chơi của bạn.</span></h1>
      <p>Từ tựa game tiếp theo đến bộ phụ kiện yêu thích. Tìm cảm hứng cho những giờ chơi của bạn.</p>
      <Link className="home-banner-link" to="/explore">Khám phá ngay <ArrowRight aria-hidden="true" size={18} /></Link>
    </div>
  </section>;
}
