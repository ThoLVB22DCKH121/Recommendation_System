import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import type { Product } from '../products/types';
import { useDemoProfile } from '../session/DemoProfile';

export interface CartItem { product: Product; quantity: number }
export interface Order { id: string; createdAt: string; items: CartItem[]; total: number; recipient: string; city: string }
interface ShopData { cart: CartItem[]; favorites: Product[]; orders: Order[] }
interface ShopContextValue extends ShopData {
  add: (product: Product) => void;
  quantity: (id: string, value: number) => void;
  toggleFavorite: (product: Product) => void;
  placeOrder: (recipient: string, city: string) => string;
}
const ShopContext = createContext<ShopContextValue | null>(null);

/** Đầu vào: giá metadata. Đầu ra: số cent hợp lệ hoặc null để chặn mua sản phẩm thiếu giá. */
export function priceCents(price: string | null): number | null {
  if (price === null || !/^\d+(\.\d+)?$/.test(price.trim())) return null;
  const cents = Math.round(Number(price) * 100);
  return Number.isSafeInteger(cents) && cents >= 0 ? cents : null;
}

/** Đầu vào: danh sách trong giỏ. Đầu ra: tổng số cent, tính bằng số nguyên để tránh sai số tiền. */
export function cartTotal(items: CartItem[]): number {
  return items.reduce((sum, item) => sum + (priceCents(item.product.price) ?? 0) * item.quantity, 0);
}

/** Đầu vào: số cent. Đầu ra: giá USD hiển thị thống nhất trong giỏ và đơn hàng. */
export function money(cents: number): string {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);
}

/** Đầu vào: children và hồ sơ hiện tại. Đầu ra: kho mua sắm tách biệt khi đổi hồ sơ. */
export function ShopProvider({ children }: { children: ReactNode }) {
  const profile = useDemoProfile();
  if (profile.loading) return <div className="container status-panel" role="status">Đang tải cửa hàng…</div>;
  const owner = profile.userId || 'guest';
  return <ProfileShop key={owner} storageKey={`gameshelf-shop-v1:${owner}`}>{children}</ProfileShop>;
}

/** Đầu vào: khóa hồ sơ, children. Đầu ra: giỏ/yêu thích/đơn mô phỏng lưu trên trình duyệt. */
function ProfileShop({ storageKey, children }: { storageKey: string; children: ReactNode }) {
  const [data, setData] = useState<ShopData>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey) || 'null');
      if (saved && Array.isArray(saved.cart) && Array.isArray(saved.favorites) && Array.isArray(saved.orders)) return saved;
    } catch { /* Dữ liệu trình duyệt hỏng hoặc bị chặn: bắt đầu phiên mới. */ }
    return { cart: [], favorites: [], orders: [] };
  });
  const [notice, setNotice] = useState('');
  const [storageError, setStorageError] = useState(false);
  useEffect(() => {
    try { localStorage.setItem(storageKey, JSON.stringify(data)); setStorageError(false); }
    catch { setStorageError(true); }
  }, [data, storageKey]);
  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(''), 3200);
    return () => window.clearTimeout(timer);
  }, [notice]);

  /** Đầu vào: sản phẩm có giá. Đầu ra: thêm/tăng số lượng tối đa 99 và thông báo kết quả. */
  function add(product: Product) {
    if (priceCents(product.price) === null) return;
    setData(current => {
      const exists = current.cart.some(item => item.product.parent_asin === product.parent_asin);
      return { ...current, cart: exists ? current.cart.map(item => item.product.parent_asin === product.parent_asin
        ? { ...item, quantity: Math.min(99, item.quantity + 1) } : item) : [...current.cart, { product, quantity: 1 }] };
    });
    setNotice('Đã cập nhật giỏ hàng.');
  }

  /** Đầu vào: parent_asin, số lượng 0..99. Đầu ra: cập nhật giỏ; 0 xóa sản phẩm. */
  function quantity(id: string, value: number) {
    if (!Number.isInteger(value) || value < 0 || value > 99) return;
    setData(current => ({ ...current, cart: current.cart.flatMap(item => item.product.parent_asin !== id ? [item]
      : value ? [{ ...item, quantity: value }] : []) }));
  }

  /** Đầu vào: sản phẩm. Đầu ra: đảo trạng thái lưu yêu thích theo parent_asin. */
  function toggleFavorite(product: Product) {
    setData(current => ({ ...current, favorites: current.favorites.some(item => item.parent_asin === product.parent_asin)
      ? current.favorites.filter(item => item.parent_asin !== product.parent_asin) : [...current.favorites, product] }));
  }

  /** Đầu vào: tên và tỉnh/thành demo. Đầu ra: mã đơn mới; lưu snapshot và xóa giỏ, không gọi backend. */
  function placeOrder(recipient: string, city: string): string {
    if (!data.cart.length || data.cart.some(item => priceCents(item.product.price) === null)) throw new Error('Giỏ hàng chưa hợp lệ.');
    const id = crypto.randomUUID();
    const order: Order = { id, createdAt: new Date().toISOString(), items: data.cart, total: cartTotal(data.cart), recipient, city };
    setData(current => ({ ...current, cart: [], orders: [order, ...current.orders] }));
    return id;
  }
  return <ShopContext.Provider value={{ ...data, add, quantity, toggleFavorite, placeOrder }}>
    {children}
    {storageError && <div className="storage-notice" role="alert">Trình duyệt không lưu được dữ liệu. Giỏ và đơn chỉ còn trong phiên này.</div>}
    <div className="shop-toast" role="status" aria-live="polite">{notice}</div>
  </ShopContext.Provider>;
}

/** Đầu vào: context của Provider. Đầu ra: dữ liệu và thao tác mua sắm của hồ sơ hiện tại. */
export function useShop() {
  const shop = useContext(ShopContext);
  if (!shop) throw new Error('ShopProvider is required');
  return shop;
}
