import { test, expect } from '@playwright/test';
import type { ProductDetail, HomeFeed } from '../src/products/api';

const product: ProductDetail = {
  parent_asin: 'TEST001', title: 'Example Switch game', store: 'Example',
  main_category: 'Video Games', average_rating: 4.5, rating_number: 12,
  price: null, image_url: 'https://invalid.example.test/image.jpg',
  categories: ['Video Games', 'Nintendo Switch'], features: ['Single player'],
  description: ['Example description.'], images: [], details: { Platform: 'Nintendo Switch' },
};

const popularItems = [product,
  { ...product, parent_asin: 'BANNER2', title: 'Popular game two' },
  { ...product, parent_asin: 'BANNER3', title: 'Popular game three' },
  { ...product, parent_asin: 'REC001', title: 'Recommended Switch game' },
];

function homeFixture(user = ''): HomeFeed {
  const known = user === 'known' || user === 'other';
  return { featured: popularItems.slice(0, 3), reason: user === 'known' || user === 'other' ? 'known_user' : user ? 'unknown_user' : 'guest',
    sections: [{ id: known ? 'for-you' : 'switch', title: known ? 'Dành cho bạn' : 'Game Nintendo Switch',
      kind: known ? 'recommendations' : 'category', description: 'Sản phẩm phù hợp trong danh mục.',
      href: known ? '/recommendations' : '/explore?group=switch', items: popularItems.slice(3) }] };
}

test.beforeEach(async ({ page }) => {
  await page.route('**/api/recommendations**', route => route.fulfill({ json:
    route.request().url().includes('/demo-settings') ? { enabled: false }
      : route.request().url().includes('/home') ? homeFixture()
      : { items: popularItems, strategy: 'popular', reason: 'guest' } }));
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
  await page.getByRole('searchbox', { name: 'Tên sản phẩm' }).press('Enter');
  await expect(page).toHaveURL(/q=Switch/);
  await page.getByRole('combobox', { name: 'Danh mục', exact: true }).selectOption('Video Games');
  await page.getByRole('button', { name: 'Trang sau' }).click();
  await expect(page).toHaveURL(/page=2/);
  await page.getByRole('link', { name: /Example Switch game/ }).click();
  await expect(page.getByRole('heading', { name: product.title })).toBeVisible();
  await expect(page.locator('.detail-price')).toHaveCount(0);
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

test('detail gallery zoom supports image selection, keyboard navigation and focus return', async ({ page }) => {
  await page.route('https://images.example.test/**', route => route.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600"><rect width="600" height="600" fill="#aaccee"/></svg>' }));
  await page.route('**/api/products/TEST001', route => route.fulfill({ json: { ...product,
    image_url: 'https://images.example.test/1.svg',
    images: [{ hi_res: 'invalid', large: 'https://images.example.test/2.svg' }, { large: 'https://images.example.test/3.svg' }],
  } }));
  await page.goto('/products/TEST001');
  await page.getByRole('button', { name: 'Xem ảnh 2', exact: true }).click();
  await expect(page.locator('.gallery-stage img')).toHaveAttribute('src', 'https://images.example.test/2.svg');
  const trigger = page.getByRole('button', { name: 'Phóng to ảnh sản phẩm' });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Ảnh sản phẩm phóng to' });
  await expect(dialog).toBeVisible();
  await expect(dialog.locator('.product-image img')).toHaveAttribute('src', 'https://images.example.test/2.svg');
  await page.keyboard.press('ArrowRight');
  await expect(dialog.locator('.product-image img')).toHaveAttribute('src', 'https://images.example.test/3.svg');
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  await expect(trigger).toBeFocused();
  expect(await page.evaluate(() => document.body.style.overflow)).not.toBe('hidden');
});

test('detail long content expands and layout fits mobile in both themes', async ({ page }) => {
  await page.route('**/api/products/TEST001', route => route.fulfill({ json: { ...product,
    description: ['Mô tả sản phẩm. '.repeat(100) + 'Nội dung cuối.'],
    features: ['Một', 'Hai', 'Ba', 'Bốn', 'Đặc điểm cuối'],
    details: { Platform: 'Nintendo Switch', Missing: null, ...Object.fromEntries(Array.from({ length: 9 }, (_, i) => [`Thông số ${i}`, `Giá trị ${i}`])) },
  } }));
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto('/products/TEST001');
  await expect(page.locator('#product-description')).not.toContainText('Nội dung cuối.');
  await page.getByRole('button', { name: 'Đọc toàn bộ mô tả' }).click();
  await expect(page.locator('#product-description')).toContainText('Nội dung cuối.');
  await page.getByRole('button', { name: 'Thu gọn mô tả' }).click();
  await expect(page.locator('#product-description')).not.toContainText('Nội dung cuối.');
  await page.getByText('Xem thêm 1 đặc điểm', { exact: true }).click();
  await expect(page.getByText('Đặc điểm cuối', { exact: true })).toBeVisible();
  await expect(page.getByText('Missing', { exact: true })).toHaveCount(0);
  await page.getByText('Xem thêm 2 thông số', { exact: true }).click();
  await expect(page.getByText('Giá trị 8', { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Giao diện tối', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('detail omits missing metadata and disables gallery motion when requested', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.route('**/api/products/TEST001', route => route.fulfill({ json: { ...product,
    image_url: null, images: [], description: [], features: [], details: {}, store: null,
  } }));
  await page.goto('/products/TEST001');
  await expect(page.getByRole('heading', { name: product.title })).toBeVisible();
  await expect(page.getByText('Chưa có ảnh', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Phóng to ảnh sản phẩm' })).toHaveCount(0);
  await expect(page.locator('.detail-bottom, .detail-highlights, .detail-price, .store-line')).toHaveCount(0);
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
  await page.getByRole('button', { name: 'Giao diện tối', exact: true }).click();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Giao diện tối', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('link', { name: /Example Switch game/ })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Giao diện tối', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

test('theme toggle supports keyboard, persists state and respects reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const toggle = page.getByRole('button', { name: 'Giao diện tối', exact: true });
  await expect(toggle).toHaveCount(1);
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await toggle.focus();
  await page.keyboard.press('Space');
  await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  expect(await page.evaluate(() => localStorage.getItem('gameshelf-theme'))).toBe('dark');
  expect(await toggle.locator('svg *').evaluateAll(nodes => nodes.every(node =>
    getComputedStyle(node).transitionDuration.split(',').every(value => parseFloat(value) === 0)))).toBe(true);
  await page.reload();
  await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  await toggle.focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(toggle).toBeFocused();
});

test('header navigation and actions fit desktop, tablet and mobile', async ({ page }) => {
  await page.goto('/');
  const header = page.locator('.store-header');
  const nav = header.getByRole('navigation', { name: 'Điều hướng chính' });
  await expect(nav).toHaveCount(1);
  await expect(page.locator('.store-sidebar')).toHaveCount(0);
  for (const width of [1440, 960, 390, 320]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(header.getByRole('link', { name: 'GameShelf', exact: true })).toBeVisible();
    await expect(header.getByRole('searchbox', { name: 'Tên sản phẩm' })).toBeVisible();
    await expect(header.getByRole('button', { name: 'Tài khoản', exact: true })).toBeVisible();
    expect(await header.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  await nav.getByRole('link', { name: 'Khám phá' }).click();
  await expect(page).toHaveURL('/explore');
  await expect(nav.getByRole('link', { name: 'Khám phá' })).toHaveAttribute('aria-current', 'page');
});

test('home shelves open the catalog and detail returns home', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Trang chủ', exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Xem sản phẩm', exact: true }).click();
  await page.getByRole('link', { name: 'Về danh sách sản phẩm' }).click();
  await expect(page).toHaveURL('/');
  await page.getByRole('link', { name: 'Xem tất cả' }).click();
  await expect(page).toHaveURL(/\/explore\?group=switch$/);
  await expect(page.getByRole('heading', { name: 'Game Nintendo Switch' })).toBeVisible();
  await page.getByRole('navigation', { name: 'Điều hướng chính' }).getByRole('link', { name: 'Trang chủ' }).click();
  await page.getByRole('searchbox', { name: 'Tên sản phẩm' }).fill('Switch');
  await page.getByRole('searchbox', { name: 'Tên sản phẩm' }).press('Enter');
  await expect(page).toHaveURL(/\/explore\?q=Switch/);
  await page.goto('/?q=Switch');
  await expect(page).toHaveURL(/\/explore\?q=Switch/);
});

test('home handles failures and fits mobile with scrollable shelves', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  let failed = true;
  await page.route('**/api/recommendations/home**', route => route.fulfill(failed
    ? { status: 503, json: { detail: 'unavailable' } }
    : { json: homeFixture() }));
  await page.goto('/');
  const shelf = page.getByRole('region', { name: 'Game Nintendo Switch', exact: true });
  await expect(page.getByRole('alert')).toContainText('Chưa tải được sản phẩm nổi bật');
  failed = false;
  await page.getByRole('button', { name: 'Thử lại', exact: true }).click();
  await expect(shelf.getByRole('link', { name: /Recommended Switch game/ })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('link', { name: 'Xem sản phẩm', exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Giao diện tối', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('recommendations load automatically and demo identity persists across reloads', async ({ page }) => {
  await page.route('**/api/recommendations**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/demo-settings')) return route.fulfill({ json: { enabled: true } });
    if (url.pathname.endsWith('/demo-users')) return route.fulfill({ json: { users: ['known', 'new'], total: 2, next_offset: null } });
    const user = url.searchParams.get('user_id');
    if (url.pathname.endsWith('/home')) return route.fulfill({ json: homeFixture(user === 'new' ? 'new' : user || '') });
    return route.fulfill({ json: { items: popularItems, strategy: user === 'known' ? 'lightgcn' : 'popular', reason: user === 'known' ? 'known_user' : user ? 'unknown_user' : 'guest' } });
  });
  await page.goto('/');
  const section = page.getByRole('region', { name: 'Khuyến nghị', exact: true });
  await expect(page.getByRole('link', { name: /Recommended Switch game/ })).toBeVisible();
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'known', exact: true }).click();
  await expect(section.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
  await page.reload();
  await expect(section.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'new', exact: true }).click();
  await expect(page.getByText(/Hồ sơ chưa có trong mô hình/)).toBeVisible();
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Game Nintendo Switch' })).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('gameshelf-demo-user'))).toBeNull();
});

test('empty home feed offers a catalog link', async ({ page }) => {
  await page.route('**/api/recommendations/home**', route => route.fulfill({ json: { featured: [], sections: [], reason: 'guest' } }));
  await page.goto('/');
  await expect(page.getByText('Chưa có sản phẩm phù hợp để giới thiệu.')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Khám phá tất cả' })).toBeVisible();
});

test('popular banner rotates without controls and respects hover and reduced motion', async ({ page }) => {
  await page.clock.install();
  await page.route('**/api/recommendations/home**', route => route.fulfill({ json: {
    featured: [product, { ...product, parent_asin: 'TEST002', title: 'Second popular game' }],
    sections: [], reason: 'guest',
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

test('home loads banner and shelves through one feed request', async ({ page }) => {
  const paths = new Set<string>();
  page.on('request', request => {
    const url = new URL(request.url());
    if (url.pathname.startsWith('/api/')) paths.add(url.pathname + url.search);
  });
  await page.goto('/');
  await expect(page.getByRole('region', { name: 'Game Nintendo Switch', exact: true }).locator('.product-card')).toHaveCount(1);
  await expect(page.locator('.product-shelf')).toHaveCount(1);
  await expect(page.locator('.product-card .product-link')).toHaveAttribute('href', '/products/REC001');
  expect([...paths].sort()).toEqual(['/api/recommendations/demo-settings', '/api/recommendations/home'].sort());
  await page.emulateMedia({ reducedMotion: 'reduce' });
  expect(await page.locator('.feature-copy').evaluate(el => getComputedStyle(el).animationName)).toBe('none');
});

test('search suggestions submit a keyword and dismiss with Escape or outside focus', async ({ page }) => {
  await page.goto('/');
  const input = page.getByRole('searchbox', { name: 'Tên sản phẩm' });
  const suggestions = page.getByRole('group', { name: 'Gợi ý từ khóa' });
  await input.click();
  await expect(suggestions).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(suggestions).toHaveCount(0);
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).focus();
  await input.focus();
  await suggestions.getByRole('button', { name: 'Nintendo Switch', exact: true }).click();
  await expect(page).toHaveURL(/\/explore\?q=Nintendo\+Switch/);
  await expect(input).toHaveValue('Nintendo Switch');
  await input.fill('');
  await expect(suggestions).toBeVisible();
  await page.getByRole('button', { name: 'Giao diện tối', exact: true }).click();
  await expect(suggestions).toHaveCount(0);
  await page.setViewportSize({ width: 375, height: 812 });
  await input.click();
  const box = await suggestions.boundingBox();
  expect(box!.x).toBeGreaterThanOrEqual(0);
  expect(box!.x + box!.width).toBeLessThanOrEqual(375);
});

test('personalized list paginates, preserves the return page and resets after changing user', async ({ page }) => {
  await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
  await page.route('**/api/recommendations**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/demo-settings')) return route.fulfill({ json: { enabled: true } });
    if (url.pathname.endsWith('/demo-users')) return route.fulfill({ json: { users: ['known', 'other'], total: 2, next_offset: null } });
    if (url.pathname.endsWith('/home')) return route.fulfill({ json: homeFixture(url.searchParams.get('user_id') || '') });
    const second = url.searchParams.get('page') === '2';
    return route.fulfill({ json: { items: second ? [product] : [{ ...product, parent_asin: 'FIRST', title: 'First page recommendation' }], strategy: 'lightgcn', reason: 'known_user', has_more: !second } });
  });
  await page.goto('/');
  await page.getByRole('link', { name: 'Xem thêm gợi ý' }).click();
  await expect(page).toHaveURL(/\/recommendations$/);
  await expect(page.getByRole('link', { name: /First page recommendation/ })).toBeVisible();
  await page.getByRole('button', { name: 'Trang sau' }).click();
  await expect(page).toHaveURL(/page=2/);
  await expect(page.getByRole('button', { name: 'Trang sau' })).toBeDisabled();
  await page.getByRole('link', { name: /Example Switch game/ }).click();
  await page.getByRole('link', { name: 'Về danh sách sản phẩm' }).click();
  await expect(page).toHaveURL(/\/recommendations\?page=2/);
  await expect(page.getByRole('link', { name: /Example Switch game/ })).toBeVisible();
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'other', exact: true }).click();
  await expect(page).toHaveURL(/\/recommendations$/);
  await expect(page.getByRole('link', { name: /First page recommendation/ })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Trang trước' })).toBeDisabled();
  await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(page.getByText('Chọn người dùng qua biểu tượng tài khoản để xem khuyến nghị cá nhân hóa.')).toBeVisible();
  await expect(page.locator('.product-card')).toHaveCount(0);
});
