import type { Product } from '../products/types';

export interface HomeFeed {
  sections: { id: string; title: string; kind: 'category' | 'recommendations'; description: string; href: string; items: Product[] }[];
  reason: 'guest' | 'known_user' | 'unknown_user';
}
