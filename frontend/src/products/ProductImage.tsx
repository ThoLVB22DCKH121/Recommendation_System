import { useState } from 'react';
import { Image } from 'lucide-react';

/**
 * Hiển thị ảnh hoặc hình thay thế nếu URL thiếu, không hợp lệ hay tải lỗi.
 * Đầu vào: src: URL hoặc null; title: văn bản thay thế; eager: tải ngay, mặc định false.
 * Đầu ra: JSX khung ảnh; chỉ chấp nhận HTTP(S), mặc định tải lazy.
 */
export function ProductImage({ src, title, eager = false }: { src: string | null; title: string; eager?: boolean }) {
  const [failed, setFailed] = useState<string | null>(null);
  const valid = src && /^https?:\/\//.test(src) && failed !== src;
  return <div className="product-image">
    {valid ? <img src={src} alt={title} loading={eager ? 'eager' : 'lazy'} onError={() => setFailed(src)} />
      : <span className="image-fallback"><Image aria-hidden="true" />Chưa có ảnh</span>}
  </div>;
}
