import { test, expect, type Page } from '@playwright/test';
import { mockApi, product } from './fixtures';

const historyItems = Array.from({ length: 11 }, (_, index) => ({
  ...product, parent_asin: index === 10 ? 'TEST001' : `HISTORY${index}`,
  title: `History product ${index + 1}`, price: '12.99',
}));

/** Đầu vào: page; đầu ra: API hồ sơ và lịch sử phân trang để kiểm thử các luồng mua sắm. */
async function mockHistory(page: Page) {
  await mockApi(page);
  await page.route('**/api/auth/settings', route => route.fulfill({ json: { enabled: true } }));
  await page.route('**/api/auth/users?**', route => route.fulfill({ json: { users: ['known', 'other'], total: 2, next_offset: null } }));
  await page.route('**/api/recommendations/history?**', route => {
    const params = new URL(route.request().url()).searchParams;
    expect(params.has('model')).toBe(false);
    const items = params.get('user_id') === 'known' ? historyItems : [{ ...product, title: 'Other profile history' }];
    const current = Number(params.get('page'));
    const limit = Number(params.get('limit'));
    return route.fulfill({ json: { items: items.slice((current - 1) * limit, current * limit),
      page: current, page_size: limit, total: items.length, total_pages: Math.ceil(items.length / limit) } });
  });
}

test.beforeEach(async ({ page }) => { await mockHistory(page); });

test('history sits directly below recommendations with five visible cards and stays fixed across models', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
  const requests: string[] = [];
  page.on('request', request => { if (request.url().includes('/api/recommendations/history?')) requests.push(request.url()); });
  await page.goto('/');
  const history = page.getByRole('region', { name: 'Lịch sử tương tác', exact: true });
  await expect(history.locator('.product-card')).toHaveCount(10);
  expect(await history.evaluate(el => el.previousElementSibling?.getAttribute('aria-label'))).toBe('Khuyến nghị');
  expect(await history.locator('.shelf-track').evaluate(el => {
    const bounds = el.getBoundingClientRect();
    return Array.from(el.children).filter(child => {
      const card = child.getBoundingClientRect();
      return card.left >= bounds.left - 1 && card.right <= bounds.right + 1;
    }).length;
  })).toBe(5);
  await expect(history.getByRole('button', { name: 'Sản phẩm tiếp theo', exact: true })).toBeEnabled();
  const original = await history.locator('h3').allTextContents();
  // StrictMode có thể chạy lại effect khi mount; chỉ đo request phát sinh do đổi model.
  const requestsBeforeSwitch = requests.length;
  for (const model of ['SASRecText', 'GRU4Rec-style', 'LightGCN']) {
    await page.getByRole('button', { name: model, exact: true }).click();
    await expect(page.getByRole('region', { name: 'Khuyến nghị', exact: true })).toHaveAttribute('aria-busy', 'false');
    await expect(history.locator('h3')).toHaveText(original);
  }
  expect(requests).toHaveLength(requestsBeforeSwitch);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('view all paginates ten items in five columns and detail returns to the same page', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
  await page.goto('/');
  await page.getByRole('region', { name: 'Lịch sử tương tác', exact: true }).getByRole('link', { name: 'Xem tất cả' }).click();
  await expect(page).toHaveURL('/history');
  await expect(page.locator('.product-card')).toHaveCount(10);
  await expect(page.locator('.product-card h3')).toHaveText(historyItems.slice(0, 10).map(item => item.title));
  expect(await page.locator('.grid').evaluate(el => getComputedStyle(el).gridTemplateColumns.split(' ').length)).toBe(5);
  await expect(page.getByText('Nguồn: tập train LightGCN · Giá hiển thị theo catalog.')).toBeVisible();
  await page.getByRole('button', { name: 'Trang sau', exact: true }).click();
  await expect(page).toHaveURL('/history?page=2');
  await expect(page.locator('.product-card')).toHaveCount(1);
  await expect(page.getByRole('button', { name: 'Trang sau', exact: true })).toBeDisabled();
  await page.getByRole('link', { name: /History product 11/ }).click();
  await page.getByRole('link', { name: 'Về danh sách sản phẩm' }).click();
  await expect(page).toHaveURL('/history?page=2');
  await expect(page.getByRole('link', { name: /History product 11/ })).toBeVisible();
  await page.reload();
  await expect(page.getByText('Trang 2 / 2')).toBeVisible();
  await page.setViewportSize({ width: 375, height: 812 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('account opens history and changing profile replaces the old list', async ({ page }) => {
  await page.goto('/login');
  await page.getByRole('button', { name: 'known', exact: true }).click();
  await page.getByRole('link', { name: 'Tài khoản: known', exact: true }).click();
  await page.getByRole('link', { name: 'Lịch sử tương tác', exact: true }).click();
  await page.getByRole('button', { name: 'Trang sau', exact: true }).click();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await page.getByRole('button', { name: 'other', exact: true }).click();
  const history = page.getByRole('region', { name: 'Lịch sử tương tác', exact: true });
  await expect(history.locator('h3')).toHaveText(['Other profile history']);
  await history.getByRole('link', { name: 'Xem tất cả' }).click();
  await expect(page).toHaveURL('/history');
  await expect(page.locator('h3')).toHaveText(['Other profile history']);
  await expect(page.getByRole('button', { name: 'Trang trước', exact: true })).toBeDisabled();
});

test('guests see no history shelf and do not request history even on the direct route', async ({ page }) => {
  const requests: string[] = [];
  page.on('request', request => { if (request.url().includes('/api/recommendations/history')) requests.push(request.url()); });
  await page.goto('/');
  await expect(page.getByRole('region', { name: 'Game Nintendo Switch', exact: true })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Lịch sử tương tác', exact: true })).toHaveCount(0);
  await page.goto('/history');
  await expect(page.getByRole('heading', { name: 'Lịch sử tương tác', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Đăng nhập', exact: true })).toBeVisible();
  expect(requests).toEqual([]);
});

test('history failure is isolated, retry recovers, and empty or out-of-range pages are clear', async ({ page }) => {
  await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
  let fail = true;
  await page.route('**/api/recommendations/history?**', route => fail
    ? route.fulfill({ status: 503, json: { detail: 'unavailable' } }) : route.fallback());
  await page.goto('/');
  const history = page.getByRole('region', { name: 'Lịch sử tương tác', exact: true });
  await expect(history.getByRole('alert')).toContainText('Chưa tải được lịch sử tương tác.');
  await expect(page.getByRole('region', { name: 'Khuyến nghị', exact: true }).locator('.product-card')).toHaveCount(4);
  await expect(page.getByRole('region', { name: 'Game Nintendo Switch', exact: true })).toBeVisible();
  fail = false;
  await history.getByRole('button', { name: 'Thử lại lịch sử' }).click();
  await expect(history.locator('.product-card')).toHaveCount(10);
  await page.goto('/history?page=999');
  await expect(page.getByText('Không có sản phẩm ở trang này.')).toBeVisible();
  await page.getByRole('button', { name: 'Về trang đầu' }).click();
  await expect(page.locator('.product-card')).toHaveCount(10);
  await page.route('**/api/recommendations/history?**', route => route.fulfill({ json: {
    items: [], page: 1, page_size: 10, total: 0, total_pages: 0,
  } }));
  await page.reload();
  await expect(page.getByText('Hồ sơ chưa có lịch sử tương tác.')).toBeVisible();
  await expect(page.getByRole('navigation', { name: 'Phân trang lịch sử' })).toHaveCount(0);
});
