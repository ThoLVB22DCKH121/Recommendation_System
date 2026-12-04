import type { Page } from '@playwright/test';
import type { ProductDetail } from '../src/products/types';
import type { HomeFeed } from '../src/home/types';

export const product: ProductDetail = {
  parent_asin: 'TEST001', title: 'Example Switch game', store: 'Example',
  main_category: 'Video Games', average_rating: 4.5, rating_number: 12,
  price: null, image_url: 'https://invalid.example.test/image.jpg',
  image_urls: [],
  categories: ['Video Games', 'Nintendo Switch'], features: ['Single player'],
  description: ['Example description.'], images: [], details: { Platform: 'Nintendo Switch' },
};

export const popularItems = [product,
  { ...product, parent_asin: 'BANNER2', title: 'Popular game two' },
  { ...product, parent_asin: 'BANNER3', title: 'Popular game three' },
  { ...product, parent_asin: 'REC001', title: 'Recommended Switch game' },
];

/** Đầu vào: ID hồ sơ giả lập. Đầu ra: dữ liệu trang chủ cho kiểm thử catalog hoặc khuyến nghị. */
export function homeFixture(user = ''): HomeFeed {
  const known = user === 'known' || user === 'other';
  return { reason: 'known_user',
    sections: [{ id: known ? 'for-you' : 'switch', title: known ? 'Dành cho bạn' : 'Game Nintendo Switch',
      kind: known ? 'recommendations' : 'category', description: 'Sản phẩm phù hợp trong danh mục.',
      href: known ? '/recommendations' : '/explore?group=switch', items: popularItems.slice(3) }] };
}

/** Đầu vào: page Playwright. Đầu ra: đăng ký API giả lập dùng chung cho các nhóm test. */
export async function mockApi(page: Page) {
  await page.route('**/api/{recommendations,auth,home}**', route => route.fulfill({ json:
    route.request().url().includes('/auth/settings') ? { enabled: false }
      : route.request().url().includes('/home') ? homeFixture()
      : { items: popularItems, strategy: null, reason: 'guest' } }));
  await page.route('https://invalid.example.test/**', route => route.abort());
  await page.route('**/api/products**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/categories')) return route.fulfill({ json: ['Video Games', 'Computers'] });
    if (url.pathname.endsWith('/missing')) return route.fulfill({ status: 404, json: { detail: 'Product not found' } });
    if (url.searchParams.get('page_size') === '8') return route.fulfill({ json: {
      items: url.searchParams.get('group') === 'switch' ? popularItems.slice(3) : [],
      page: 1, page_size: 8, total: url.searchParams.get('group') === 'switch' ? 1 : 0, total_pages: 1,
    } });
    if (url.pathname.endsWith('/REC001')) return route.fulfill({ json: popularItems[3] });
    if (url.pathname.endsWith('/TEST001')) return route.fulfill({ json: product });
    return route.fulfill({ json: { items: url.searchParams.get('q') === 'nothing' ? [] : [product], page: Number(url.searchParams.get('page') || 1), page_size: 24, total: url.searchParams.get('q') === 'nothing' ? 0 : 48, total_pages: 2 } });
  });
}
