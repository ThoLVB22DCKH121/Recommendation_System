/**
 * Định dạng giá từ metadata thành đô la Mỹ.
 * Đầu vào: price là chuỗi số không âm hoặc null.
 * Đầu ra: chuỗi như $14.99; null nếu thiếu giá hoặc giá không hợp lệ.
 */
export function formatPrice(price: string | null): string | null {
  if (price === null || !/^\d+(\.\d+)?$/.test(price.trim())) return null;
  const value = Number(price);
  if (!Number.isFinite(value)) return null;
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(value);
}
