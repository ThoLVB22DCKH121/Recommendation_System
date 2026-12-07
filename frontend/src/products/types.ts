export interface Product {
  parent_asin: string;
  title: string;
  store: string | null;
  main_category: string | null;
  average_rating: number;
  rating_number: number;
  price: string | null;
  images: Record<string, unknown>[];
}

export interface ProductDetail extends Product {
  categories: string[];
  features: string[];
  description: string[];
  details: Record<string, unknown>;
}

export interface ProductPage {
  items: Product[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}
