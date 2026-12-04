import { useEffect, useId, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import type { Product } from './types';
import { ProductCard } from './ProductCard';

/**
 * Hiển thị hàng sản phẩm với mũi tên dịch từng thẻ, không hiện thanh cuộn.
 * Đầu vào: products là danh sách đã xếp thứ tự; backTo là đường dẫn quay lại.
 * Đầu ra: JSX hàng sản phẩm; nút bị vô hiệu hóa ở đầu/cuối, hỗ trợ vuốt và bàn phím.
 */
export function ProductShelfTrack({ products, backTo }: { products: Product[]; backTo: string }) {
  const track = useRef<HTMLDivElement>(null);
  const id = useId();
  const [edges, setEdges] = useState({ previous: false, next: false });

  useEffect(() => {
    // Đổi danh sách thì về đầu hàng; theo dõi cuộn/resize để bật tắt hai mũi tên.
    const element = track.current;
    if (!element) return;
    element.scrollLeft = 0;
    /**
     * Đồng bộ nút theo vị trí và chiều rộng hàng.
     * Đầu vào: kích thước/vị trí DOM hiện tại. Đầu ra: cập nhật state đầu/cuối.
     */
    const update = () => setEdges({
      previous: element.scrollLeft > 1,
      next: element.scrollLeft < element.scrollWidth - element.clientWidth - 1,
    });
    update();
    element.addEventListener('scroll', update, { passive: true });
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => { element.removeEventListener('scroll', update); observer.disconnect(); };
  }, [products]);

  /**
   * Di chuyển một sản phẩm theo chiều bấm.
   * Đầu vào: direction là -1 hoặc 1. Đầu ra: cuộn DOM, tắt animation khi người dùng giảm chuyển động.
   */
  function move(direction: -1 | 1) {
    const element = track.current;
    if (!element || element.children.length < 2) return;
    const first = element.children[0].getBoundingClientRect();
    // Khoảng cách giữa hai thẻ đã gồm gap CSS, nên mỗi lần bấm dịch đúng một item.
    const second = element.children[1].getBoundingClientRect();
    element.scrollBy({
      left: direction * (second.left - first.left),
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    });
  }

  return <div className="shelf-carousel">
    {(edges.previous || edges.next) && <div className="shelf-arrows">
      <button className="shelf-arrow shelf-arrow-previous" aria-label="Sản phẩm trước" aria-controls={id} disabled={!edges.previous} onClick={() => move(-1)}><ChevronLeft aria-hidden="true" /></button>
      <button className="shelf-arrow shelf-arrow-next" aria-label="Sản phẩm tiếp theo" aria-controls={id} disabled={!edges.next} onClick={() => move(1)}><ChevronRight aria-hidden="true" /></button>
    </div>}
    <div id={id} ref={track} className="shelf-track">
      {products.map(product => <ProductCard key={product.parent_asin} product={product} backTo={backTo} />)}
    </div>
  </div>;
}
