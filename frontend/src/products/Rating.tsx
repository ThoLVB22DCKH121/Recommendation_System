import { Star } from 'lucide-react';

/**
 * Hiển thị điểm và số lượt đánh giá theo định dạng tiếng Việt.
 * Đầu vào: value: điểm trên thang 5; count: số lượt đánh giá tùy chọn.
 * Đầu ra: JSX dòng điểm, biểu tượng sao và số đánh giá.
 */
export function Rating({ value, count }: { value: number; count?: number }) {
  return <p className="rating">
    <strong><Star aria-hidden="true" /> {value.toLocaleString('vi-VN')} / 5</strong>
    {count !== undefined && <span>({count.toLocaleString('vi-VN')} đánh giá)</span>}
  </p>;
}
