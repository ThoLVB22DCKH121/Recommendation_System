import type { Product } from '../products/types';

export interface RecommendationPage {
  items: Product[];
  strategy: 'lightgcn' | null;
  reason: 'known_user' | 'guest' | 'unknown_user';
  has_more: boolean;
}
