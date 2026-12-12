import { test, expect } from '@playwright/test';
import { mockApi, product } from './fixtures';

test.beforeEach(async ({ page }) => { await mockApi(page); });

test('personalized list paginates, preserves the return page and resets after changing user', async ({ page }) => {
  await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
  await page.route('**/api/{recommendations,auth}**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/history')) return route.fallback();
    if (url.pathname.endsWith('/auth/settings')) return route.fulfill({ json: { enabled: true } });
    if (url.pathname.endsWith('/auth/users')) return route.fulfill({ json: { users: ['known', 'other'], total: 2, next_offset: null } });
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
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await page.getByRole('button', { name: 'other', exact: true }).click();
  await expect(page).toHaveURL('/');
  await page.getByRole('link', { name: 'Xem thêm gợi ý' }).click();
  await expect(page).toHaveURL(/\/recommendations$/);
  await expect(page.getByRole('link', { name: /First page recommendation/ })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Trang trước' })).toBeDisabled();
  await expect(page.getByRole('link', { name: 'Tài khoản', exact: true })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Đăng xuất', exact: true })).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('gameshelf-demo-user'))).toBe('other');
});


for (const [model, label] of [['sasrectext', 'SASRecText'], ['gru4rec', 'GRU4Rec-style']]) {
  test(`${label} home model switch preserves profile, catalog, pagination and selection after returning`, async ({ page }) => {
    await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
    await page.route('**/api/auth/settings', route => route.fulfill({ json: { enabled: true } }));
    let failSelected = false;
    await page.route('**/api/recommendations?**', async route => {
      const params = new URL(route.request().url()).searchParams;
      expect(params.get('user_id')).toBe('known');
      const requestedModel = params.get('model');
      if (requestedModel === model && failSelected) return route.fulfill({ status: 503, json: { detail: 'unavailable' } });
      const second = params.get('page') === '2';
      return route.fulfill({ json: { items: [{ ...product, title: `${requestedModel} suggestion ${second ? 2 : 1}` }], strategy: requestedModel, reason: 'known_user', has_more: !second } });
    });
    await page.goto('/');
    const shelf = page.getByRole('region', { name: 'Khuyến nghị', exact: true });
    await expect(shelf.getByRole('link', { name: /lightgcn suggestion 1/ })).toBeVisible();
    await page.getByRole('button', { name: label, exact: true }).click();
    await expect(page.getByRole('button', { name: label, exact: true })).toHaveAttribute('aria-pressed', 'true');
    await expect(shelf.getByRole('link', { name: new RegExp(`${model} suggestion 1`) })).toBeVisible();
    await expect(page.getByRole('region', { name: 'Game Nintendo Switch', exact: true })).toBeVisible();
    await shelf.getByRole('link', { name: 'Xem thêm gợi ý' }).click();
    await expect(page).toHaveURL(new RegExp(`model=${model}`));
    await page.getByRole('button', { name: 'Trang sau', exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`model=${model}`));
    await expect(page.getByRole('link', { name: new RegExp(`${model} suggestion 2`) })).toBeVisible();
    await page.getByRole('link', { name: new RegExp(`${model} suggestion 2`) }).click();
    await page.getByRole('link', { name: 'Về danh sách sản phẩm' }).click();
    await expect(page).toHaveURL(new RegExp(`page=2&model=${model}`));
    await expect(page.getByRole('link', { name: new RegExp(`${model} suggestion 2`) })).toBeVisible();
    await page.getByRole('navigation', { name: 'Điều hướng chính' }).getByRole('link', { name: 'Trang chủ' }).click();
    await expect(page.getByRole('button', { name: label, exact: true })).toHaveAttribute('aria-pressed', 'true');
    failSelected = true;
    await page.reload();
    await expect(page.getByRole('alert')).toContainText(label);
    await page.getByRole('button', { name: 'LightGCN', exact: true }).click();
    await expect(shelf.getByRole('link', { name: /lightgcn suggestion 1/ })).toBeVisible();
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByRole('button', { name: label, exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({ path: `test-results/${model}-switch-mobile.png`, fullPage: true });
  });
}

test('guest cannot select a recommendation model or call ranking', async ({ page }) => {
  const requests: string[] = [];
  page.on('request', request => { if (request.url().includes('/api/recommendations')) requests.push(request.url()); });
  await page.goto('/');
  await expect(page.getByRole('region', { name: 'Game Nintendo Switch', exact: true })).toBeVisible();
  await expect(page.getByRole('group', { name: 'Mô hình khuyến nghị' })).toHaveCount(0);
  expect(requests).toEqual([]);
});

test('rapid model switching cannot replace the current model with a late response', async ({ page }) => {
  await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
  await page.route('**/api/auth/settings', route => route.fulfill({ json: { enabled: true } }));
  let release: () => void = () => {};
  const delayed = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/recommendations?**', async route => {
    const model = new URL(route.request().url()).searchParams.get('model');
    if (model === 'sasrectext') await delayed;
    await route.fulfill({ json: { items: [{ ...product, title: `${model} result` }], strategy: model, reason: 'known_user', has_more: false } });
  });
  await page.goto('/');
  const shelf = page.getByRole('region', { name: 'Khuyến nghị', exact: true });
  await expect(shelf.getByRole('link', { name: /lightgcn result/ })).toBeVisible();
  const request = page.waitForRequest(url => url.url().includes('model=sasrectext'));
  await page.getByRole('button', { name: 'SASRecText', exact: true }).click();
  await request;
  await expect(shelf.getByRole('link', { name: /lightgcn result/ })).toHaveCount(0);
  await page.getByRole('button', { name: 'LightGCN', exact: true }).click();
  release();
  await expect(shelf.getByRole('link', { name: /lightgcn result/ })).toBeVisible();
  await expect(shelf.getByRole('link', { name: /sasrectext result/ })).toHaveCount(0);
});
