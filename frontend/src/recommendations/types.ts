import type { Product } from '../products/types';

export interface RecommendationPage {
  items: Product[];
  strategy: 'lightgcn' | 'sasrectext' | null;
  reason: 'known_user' | 'guest' | 'unknown_user';
  has_more: boolean;
}
