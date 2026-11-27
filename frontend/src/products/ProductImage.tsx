import { useState } from 'react';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faImage } from '@fortawesome/free-solid-svg-icons';

export function ProductImage({ src, title, eager = false }: { src: string | null; title: string; eager?: boolean }) {
  const [failed, setFailed] = useState<string | null>(null);
  const valid = src && /^https?:\/\//.test(src) && failed !== src;
  return <div className="product-image">
    {valid ? <img src={src} alt={title} loading={eager ? 'eager' : 'lazy'} onError={() => setFailed(src)} />
      : <span className="image-fallback"><FontAwesomeIcon icon={faImage} aria-hidden="true" />Chưa có ảnh</span>}
  </div>;
}
