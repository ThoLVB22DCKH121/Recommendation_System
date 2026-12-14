import type { Page } from '@playwright/test';
import type { ProductDetail } from '../src/products/types';

export const product: ProductDetail = {
  parent_asin: 'TEST001', title: 'Example Switch game', store: 'Example',
  main_category: 'Video Games', average_rating: 4.5, rating_number: 12,
  price: null,
  categories: ['Video Games', 'Nintendo Switch'], features: ['Single player'],
  description: ['Example description.'], images: [], details: { Platform: 'Nintendo Switch' },
};

export const popularItems = [product,
  { ...product, parent_asin: 'BANNER2', title: 'Popular game two' },
  { ...product, parent_asin: 'BANNER3', title: 'Popular game three' },
  { ...product, parent_asin: 'REC001', title: 'Recommended Switch game' },
];

/** Đầu vào: page Playwright. Đầu ra: đăng ký API giả lập dùng chung cho các nhóm test. */
export async function mockApi(page: Page) {
  await page.route('**/api/auth/users?**', route => route.fulfill({ json: {
    users: ['known', 'other'], total: 2, next_offset: null,
  } }));
  await page.route('**/api/recommendations?**', route => route.fulfill({ json: {
    items: popularItems, strategy: 'lightgcn', reason: 'known_user', has_more: false,
  } }));
  await page.route('**/api/recommendations/history?**', route => route.fulfill({ json: {
    items: [], page: 1, page_size: 10, total: 0, total_pages: 0,
  } }));
  await page.route('https://invalid.example.test/**', route => route.abort());
  await page.route('**/api/products**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/reviews')) {
      const reviews = Array.from({ length: 6 }, (_, i) => ({ review_id: i + 1, user_id: `REVIEWER${i}`, rating: i === 0 ? 5 : 4,
        title: `Review ${i + 1}`, text: i === 0 ? '<script>không chạy</script>' : 'Nhận xét từ API kiểm thử.', reviewed_at: '2024-01-02T00:00:00Z', helpful_vote: i, verified_purchase: i === 0 }));
      const filtered = reviews.filter(item => !url.searchParams.has('rating') || item.rating === Number(url.searchParams.get('rating')));
      const pageNumber = Number(url.searchParams.get('page') || 1);
      return route.fulfill({ json: { items: filtered.slice((pageNumber - 1) * 5, pageNumber * 5), page: pageNumber, page_size: 5, total: filtered.length, total_pages: Math.ceil(filtered.length / 5) } });
    }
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
