export interface Product {
  parent_asin: string;
  title: string;
  store: string | null;
  main_category: string | null;
  average_rating: number;
  rating_number: number;
  price: string | null;
  image_url: string | null;
  image_urls: string[];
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
