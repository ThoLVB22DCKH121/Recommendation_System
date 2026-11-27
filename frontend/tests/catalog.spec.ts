import { test, expect } from '@playwright/test';

test('select GRU and Top 20 while retaining the demo profile', async ({ page }) => {
  let lastLimit = '';
  await page.route('**/api/recommendations**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/demo-settings')) return route.fulfill({ json: { enabled: true } });
    if (url.pathname.endsWith('/models')) return route.fulfill({ json: { models: [
      { id: 'lightgcn', name: 'LightGCN' }, { id: 'gru4rec', name: 'GRU4Rec-style' },
    ] } });
    if (url.pathname.endsWith('/demo-users')) return route.fulfill({ json: { users: ['known'], total: 1, next_offset: null } });
    const gru = url.searchParams.get('model') === 'gru4rec';
    lastLimit = url.searchParams.get('limit') ?? '';
    return route.fulfill({ json: { items: [product], strategy: gru ? 'gru4rec' : 'popular',
      reason: gru ? 'known_user' : 'guest', history_length: gru ? 3 : null, seen_policy: gru ? 'keep_seen' : 'not_applicable' } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'known', exact: true }).click();
  await page.getByRole('combobox', { name: 'Mô hình gợi ý', exact: true }).selectOption('gru4rec');
  await expect(page.getByRole('region', { name: 'Khuyến nghị', exact: true })).toContainText('GRU4Rec đọc 3 tương tác');
  await page.getByRole('combobox', { name: 'Số gợi ý', exact: true }).selectOption('20');
  await expect.poll(() => lastLimit).toBe('20');
  await page.reload();
  await expect(page.getByRole('combobox', { name: 'Mô hình gợi ý', exact: true })).toHaveValue('gru4rec');
});
import type { ProductDetail } from '../src/products/api';

const product: ProductDetail = {
  parent_asin: 'TEST001', title: 'Example Switch game', store: 'Example',
  main_category: 'Video Games', average_rating: 4.5, rating_number: 12,
  price: null, image_url: 'https://invalid.example.test/image.jpg',
  categories: ['Video Games', 'Nintendo Switch'], features: ['Single player'],
  description: ['Example description.'], images: [], details: { Platform: 'Nintendo Switch' },
};

test.beforeEach(async ({ page }) => {
  await page.route('**/api/recommendations**', route => route.fulfill({ json:
    route.request().url().includes('/demo-settings') ? { enabled: false }
      : { items: [product], strategy: 'popular', reason: 'guest' } }));
  await page.route('https://invalid.example.test/**', route => route.abort());
  await page.route('**/api/products**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/categories')) return route.fulfill({ json: ['Video Games', 'Computers'] });
    if (url.pathname.endsWith('/missing')) return route.fulfill({ status: 404, json: { detail: 'Product not found' } });
    if (url.pathname.endsWith('/TEST001')) return route.fulfill({ json: product });
    return route.fulfill({ json: { items: url.searchParams.get('q') === 'nothing' ? [] : [product], page: Number(url.searchParams.get('page') || 1), page_size: 24, total: url.searchParams.get('q') === 'nothing' ? 0 : 48, total_pages: 2 } });
  });
});

test('search, category and pagination live in the URL; detail returns to filters', async ({ page }) => {
  await page.goto('/explore');
  await page.getByRole('searchbox', { name: 'Tên sản phẩm' }).fill('Switch');
  await page.getByRole('button', { name: 'Tìm kiếm', exact: true }).click();
  await expect(page).toHaveURL(/q=Switch/);
  await page.getByRole('combobox', { name: 'Danh mục', exact: true }).selectOption('Video Games');
  await page.getByRole('button', { name: 'Trang sau' }).click();
  await expect(page).toHaveURL(/page=2/);
  await page.getByRole('link', { name: /Example Switch game/ }).click();
  await expect(page.getByRole('heading', { name: product.title })).toBeVisible();
  await expect(page.getByText('Chưa có thông tin giá.')).toBeVisible();
  await page.getByRole('link', { name: 'Về danh sách sản phẩm' }).click();
  await expect(page).toHaveURL(/page=2/);
  await expect(page.getByRole('combobox', { name: 'Danh mục', exact: true })).toHaveValue('Video Games');
  await page.reload();
  await expect(page.getByRole('searchbox', { name: 'Tên sản phẩm' })).toHaveValue('Switch');
  await page.getByRole('button', { name: 'Bỏ danh mục Video Games' }).click();
  await expect(page).not.toHaveURL(/category=|page=/);
  await expect(page).toHaveURL(/q=Switch/);
  await page.getByRole('button', { name: 'Bỏ từ khóa Switch' }).click();
  await expect(page.getByRole('searchbox', { name: 'Tên sản phẩm' })).toHaveValue('');
});

test('empty results, missing product and failed images have useful fallbacks', async ({ page }) => {
  await page.goto('/explore');
  await expect(page.getByText('Chưa có ảnh')).toBeVisible();
  await page.goto('/?q=nothing');
  await expect(page.getByText('Chưa tìm thấy sản phẩm phù hợp')).toBeVisible();
  await page.getByRole('button', { name: 'Xem tất cả sản phẩm' }).click();
  await expect(page.getByRole('link', { name: /Example Switch game/ })).toBeVisible();
  await page.goto('/products/missing');
  await expect(page.getByRole('heading', { name: 'Sản phẩm không tồn tại' })).toBeVisible();
});

test('API failures can be retried without fabricated product data', async ({ page }) => {
  let failed = true;
  await page.route('**/api/products?**', route => route.fulfill(failed
    ? { status: 503, json: { detail: 'unavailable' } }
    : { json: { items: [product], page: 1, page_size: 24, total: 1, total_pages: 1 } }));
  await page.goto('/explore');
  await expect(page.getByRole('alert')).toContainText('Không thể tải sản phẩm');
  failed = false;
  await page.getByRole('button', { name: 'Thử lại', exact: true }).click();
  await expect(page.getByRole('link', { name: /Example Switch game/ })).toBeVisible();
});

test('theme persists and mobile layout fits without horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto('/explore');
  await page.getByRole('button', { name: 'Tối', exact: true }).click();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Tối', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('link', { name: /Example Switch game/ })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Sáng', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

test('home shelves open the catalog and detail returns home', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Trang chủ', exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Xem sản phẩm', exact: true }).click();
  await page.getByRole('link', { name: 'Về danh sách sản phẩm' }).click();
  await expect(page).toHaveURL('/');
  await page.getByRole('region', { name: 'Khám phá Video Games', exact: true }).getByRole('link', { name: 'Xem tất cả' }).click();
  await expect(page).toHaveURL(/\/explore\?category=Video\+Games/);
  await expect(page.getByRole('combobox', { name: 'Danh mục', exact: true })).toHaveValue('Video Games');
  await page.getByRole('navigation', { name: 'Điều hướng chính' }).getByRole('link', { name: 'Trang chủ' }).click();
  await page.getByRole('searchbox', { name: 'Tên sản phẩm' }).fill('Switch');
  await page.getByRole('button', { name: 'Tìm kiếm', exact: true }).click();
  await expect(page).toHaveURL(/\/explore\?q=Switch/);
  await page.goto('/?q=Switch');
  await expect(page).toHaveURL(/\/explore\?q=Switch/);
});

test('home handles failures and fits mobile with scrollable shelves', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  let failed = true;
  await page.route('**/api/products?**', route => route.fulfill(failed
    ? { status: 503, json: { detail: 'unavailable' } }
    : { json: { items: [product], page: 1, page_size: 8, total: 1, total_pages: 1 } }));
  await page.goto('/');
  const shelf = page.getByRole('region', { name: 'Được đánh giá nhiều', exact: true });
  await expect(shelf.getByRole('alert')).toContainText('Không thể tải sản phẩm');
  failed = false;
  await shelf.getByRole('button', { name: 'Thử lại', exact: true }).click();
  await expect(shelf.getByRole('link', { name: /Example Switch game/ })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('link', { name: 'Xem sản phẩm', exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Tối', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('recommendations load automatically and demo identity persists across reloads', async ({ page }) => {
  await page.route('**/api/recommendations**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/demo-settings')) return route.fulfill({ json: { enabled: true } });
    if (url.pathname.endsWith('/demo-users')) return route.fulfill({ json: { users: ['known', 'new'], total: 2, next_offset: null } });
    const user = url.searchParams.get('user_id');
    return route.fulfill({ json: { items: [product], strategy: user === 'known' ? 'lightgcn' : 'popular', reason: user === 'known' ? 'known_user' : user ? 'unknown_user' : 'guest' } });
  });
  await page.goto('/');
  const section = page.getByRole('region', { name: 'Khuyến nghị', exact: true });
  await expect(section.getByRole('link', { name: /Example Switch game/ })).toBeVisible();
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'known', exact: true }).click();
  await expect(section.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
  await page.reload();
  await expect(section.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'new', exact: true }).click();
  await expect(section.getByText(/Chưa có lịch sử cho ID này/)).toBeVisible();
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(section.getByText('Sản phẩm Video Games được nhiều người đánh giá.')).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('gameshelf-demo-user'))).toBeNull();
});

test('recommendation errors retry independently of the catalog', async ({ page }) => {
  let failed = true;
  await page.route('**/api/recommendations?**', route => route.fulfill(failed
    ? { status: 503, json: { detail: 'Recommendation model unavailable' } }
    : { json: { items: [product], strategy: 'popular', reason: 'guest' } }));
  await page.goto('/');
  const section = page.getByRole('region', { name: 'Khuyến nghị', exact: true });
  await expect(section.getByRole('alert')).toContainText('Chưa tải được khuyến nghị');
  await expect(page.getByRole('link', { name: 'Xem sản phẩm', exact: true })).toBeVisible();
  failed = false;
  await section.getByRole('button', { name: 'Thử lại khuyến nghị' }).click();
  await expect(section.locator('.product-card')).toHaveCount(1);
});

test('popular banner rotates without controls and respects hover and reduced motion', async ({ page }) => {
  await page.clock.install();
  await page.route('**/api/products?**', route => route.fulfill({ json: {
    items: [product, { ...product, parent_asin: 'TEST002', title: 'Second popular game' }],
    page: 1, page_size: 8, total: 2, total_pages: 1,
  } }));
  await page.goto('/');
  const banner = page.getByRole('region', { name: 'Sản phẩm nổi bật', exact: true });
  await expect(banner.getByRole('heading', { name: product.title })).toBeVisible();
  await page.clock.fastForward(6100);
  await expect(banner.getByRole('heading', { name: 'Second popular game' })).toBeVisible();
  await banner.hover();
  await page.clock.fastForward(12000);
  await expect(banner.getByRole('heading', { name: 'Second popular game' })).toBeVisible();
  await expect(banner.getByRole('button')).toHaveCount(0);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.reload();
  await expect(banner.getByRole('heading', { name: product.title })).toBeVisible();
  await page.clock.fastForward(12000);
  await expect(banner.getByRole('heading', { name: product.title })).toBeVisible();
  await expect(banner.getByRole('button', { name: 'Tạm dừng tự chuyển' })).toHaveCount(0);
});

test('account menu closes with Escape and fits on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto('/explore');
  const trigger = page.getByRole('button', { name: 'Tài khoản', exact: true });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Tài khoản' });
  await expect(dialog).toBeVisible();
  const bounds = await dialog.boundingBox();
  expect(bounds!.x).toBeGreaterThanOrEqual(0);
  expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(375);
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('user picker scrolls inside a bounded list and supports search and pages', async ({ page }) => {
  await page.route('**/api/recommendations/demo-settings', route => route.fulfill({ json: { enabled: true } }));
  await page.route('**/api/recommendations/demo-users?**', route => {
    const params = new URL(route.request().url()).searchParams;
    const filtered = params.get('q') === 'last';
    const offset = Number(params.get('offset'));
    return route.fulfill({ json: filtered || offset ? { users: ['last'], total: filtered ? 1 : 51, next_offset: null }
      : { users: Array.from({ length: 50 }, (_, i) => `USER${i}`), total: 51, next_offset: 50 } });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  const list = page.getByRole('group', { name: 'Chọn người dùng' });
  await expect(list.getByRole('button')).toHaveCount(50);
  const size = await list.evaluate(el => ({ height: el.clientHeight, scroll: el.scrollHeight }));
  expect(size.height).toBeLessThanOrEqual(240);
  expect(size.scroll).toBeGreaterThan(size.height);
  await page.getByRole('button', { name: 'Sau', exact: true }).click();
  await expect(list.getByRole('button', { name: 'last', exact: true })).toBeVisible();
  await page.getByRole('searchbox', { name: 'Tìm người dùng' }).fill('last');
  await page.getByRole('button', { name: 'Tìm', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Trước', exact: true })).toHaveCount(0);
  await expect(list.getByRole('button')).toHaveCount(1);
});
