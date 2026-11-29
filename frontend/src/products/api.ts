export interface Product {
  parent_asin: string;
  title: string;
  store: string | null;
  main_category: string | null;
  average_rating: number;
  rating_number: number;
  price: string | null;
  image_url: string | null;
}

export interface ProductDetail extends Product {
  categories: string[];
  features: string[];
  description: string[];
  images: Record<string, unknown>[];
  details: Record<string, unknown>;
}

export interface ProductPage {
  items: Product[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface RecommendationPage {
  items: Product[];
  strategy: 'lightgcn' | 'popular';
  reason: 'known_user' | 'guest' | 'unknown_user';
  has_more: boolean;
}

export interface HomeFeed {
  featured: (Product & { banner_image_url?: string | null })[];
  sections: { id: string; title: string; kind: 'category' | 'recommendations'; description: string; href: string; items: Product[] }[];
  reason: 'guest' | 'known_user' | 'unknown_user';
}

export const groupTitles: Record<string, string> = {
  switch: 'Game Nintendo Switch', playstation: 'Game PlayStation', xbox: 'Game Xbox', pc: 'Game PC',
  controllers: 'Tay cầm chơi game', headsets: 'Tai nghe gaming', keyboard_mouse: 'Bàn phím và chuột gaming',
  vr: 'Thiết bị và phụ kiện VR', retro: 'Game hệ máy cũ',
};

export class ApiError extends Error {
  /**
   * Tạo lỗi API có thông báo hiển thị cho người dùng.
   * Đầu vào: status: mã trạng thái HTTP.
   * Đầu ra: ApiError giữ status và message; HTTP 404 có thông báo riêng.
   */
  constructor(public status: number) {
    super(status === 404 ? 'Không tìm thấy sản phẩm này.' : 'Chưa thể tải dữ liệu. Vui lòng thử lại.');
  }
}

/**
 * Gọi API JSON có hỗ trợ hủy request.
 * Đầu vào: path: đường dẫn API; signal: AbortSignal để hủy.
 * Đầu ra: Promise<T> dữ liệu JSON; ném ApiError nếu HTTP không thành công, truyền lỗi mạng/hủy/JSON ra ngoài.
 */
export async function getJson<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal, headers: { Accept: 'application/json' } });
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}
