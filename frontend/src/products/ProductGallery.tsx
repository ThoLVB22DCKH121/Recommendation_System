import { useEffect, useRef, useState } from 'react';
import { Expand, X, ChevronLeft, ChevronRight } from 'lucide-react';
import { ProductImage } from './ProductImage';

/**
 * Hiển thị bộ ảnh và hộp thoại phóng to có điều khiển bằng bàn phím.
 * Đầu vào: images là các URL hợp lệ không trùng; title là tên sản phẩm.
 * Đầu ra: JSX gallery; dialog khóa cuộn nền và trả focus về nút mở khi đóng.
 */
export function ProductGallery({ images, title }: { images: string[]; title: string }) {
  const [selected, setSelected] = useState(0);
  const [zoomed, setZoomed] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const active = images[selected] ?? null;

  useEffect(() => {
    // Khóa cuộn nền khi xem ảnh lớn và khôi phục trạng thái cũ khi đóng.
    if (!zoomed) return;
    const element = dialog.current!;
    const previousOverflow = document.body.style.overflow;
    element.showModal();
    document.body.style.overflow = 'hidden';
    return () => { element.close(); document.body.style.overflow = previousOverflow; };
  }, [zoomed]);

  /** Đổi ảnh trong dialog. Đầu vào: bước -1 hoặc 1. Đầu ra: void, cập nhật chỉ số vòng quanh bộ ảnh. */
  function step(direction: number) {
    setSelected(value => (value + direction + images.length) % images.length);
  }

  return <div className="detail-gallery">
    {active ? <button className="gallery-stage" aria-label="Phóng to ảnh sản phẩm" onClick={() => setZoomed(true)}>
      <ProductImage key={active} src={active} title={title} eager />
      <span className="gallery-zoom-hint"><Expand aria-hidden="true" /> Phóng to</span>
    </button> : <ProductImage src={null} title={title} />}
    {images.length > 0 && <div className="gallery-caption"><span>Ảnh sản phẩm</span><span aria-live="polite">{selected + 1} / {images.length}</span></div>}
    {images.length > 1 && <div className="gallery-thumbnails" role="group" aria-label="Ảnh sản phẩm">
      {images.map((src, i) => <button key={src} aria-label={`Xem ảnh ${i + 1}`} aria-pressed={selected === i} onClick={() => setSelected(i)}>
        <ProductImage src={src} title={`Ảnh ${i + 1} của ${title}`} />
      </button>)}
    </div>}
    <dialog ref={dialog} className="image-dialog" aria-label="Ảnh sản phẩm phóng to" onCancel={() => setZoomed(false)}
      onClose={() => setZoomed(false)} onClick={event => { if (event.target === event.currentTarget) setZoomed(false); }}
      onKeyDown={event => {
        if (images.length > 1 && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
          event.preventDefault(); step(event.key === 'ArrowRight' ? 1 : -1);
        }
      }}>
      <div className="image-dialog-header"><p>{title}</p><button autoFocus aria-label="Đóng ảnh phóng to" onClick={() => setZoomed(false)}><X /></button></div>
      {zoomed && <ProductImage src={active} title={title} eager />}
      {images.length > 1 && <div className="image-dialog-controls">
        <button aria-label="Ảnh trước" onClick={() => step(-1)}><ChevronLeft /></button>
        <span aria-live="polite">{selected + 1} / {images.length}</span>
        <button aria-label="Ảnh sau" onClick={() => step(1)}><ChevronRight /></button>
      </div>}
    </dialog>
  </div>;
}
