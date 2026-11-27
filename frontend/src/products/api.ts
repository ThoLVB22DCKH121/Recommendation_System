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

export class ApiError extends Error {
  constructor(public status: number) {
    super(status === 404 ? 'Không tìm thấy sản phẩm này.' : 'Chưa thể tải dữ liệu. Vui lòng thử lại.');
  }
}

export async function getJson<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal, headers: { Accept: 'application/json' } });
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}
