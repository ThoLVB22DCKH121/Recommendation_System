import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';
import { faStar } from '@fortawesome/free-solid-svg-icons';

export function Rating({ value, count }: { value: number; count: number }) {
  return <p className="rating">
    <strong><FontAwesomeIcon icon={faStar} aria-hidden="true" /> {value.toLocaleString('vi-VN')} / 5</strong>
    <span>({count.toLocaleString('vi-VN')} đánh giá)</span>
  </p>;
}
