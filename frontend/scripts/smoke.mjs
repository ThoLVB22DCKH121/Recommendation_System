import { chromium, expect } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

const browser = await chromium.launch({ channel: 'chrome' });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await mkdir('test-results/live', { recursive: true });
  await page.goto('http://127.0.0.1:5173/');
  await expect(page.locator('.product-card')).toHaveCount(24);
  const recommendations = page.getByRole('region', { name: 'Khuyến nghị', exact: true });
  await expect(recommendations.locator('.product-card')).toHaveCount(8);
  const settings = await (await page.request.get('http://127.0.0.1:5173/api/recommendations/demo-settings')).json();
  if (settings.enabled) {
    await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
    await expect(page.getByRole('group', { name: 'Chọn người dùng' }).getByRole('button')).toHaveCount(50);
    await page.screenshot({ path: 'test-results/live/user-menu.png' });
    await page.getByRole('button', { name: 'AEVPPTMG43C6GWSR7I2UGRQN7WFQ', exact: true }).click();
    await expect(recommendations.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
    await expect(recommendations.locator('.product-card')).toHaveCount(8);
    const result = await (await page.request.get('http://127.0.0.1:5173/api/recommendations?user_id=AEVPPTMG43C6GWSR7I2UGRQN7WFQ&limit=8')).json();
    expect(result.strategy).toBe('lightgcn');
    expect(await recommendations.locator('.product-link').evaluateAll(nodes => nodes.map(node => node.getAttribute('href'))))
      .toEqual(result.items.map(item => `/products/${item.parent_asin}`));
    await page.reload();
    await expect(recommendations.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
    await recommendations.scrollIntoViewIfNeeded();
    await page.screenshot({ path: 'test-results/live/recommendations.png' });
    await page.getByRole('button', { name: 'Tài khoản', exact: true }).click();
    await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
    await expect(recommendations.getByRole('heading', { name: 'Gợi ý khám phá' })).toBeVisible();
    await page.evaluate(() => window.scrollTo(0, 0));
  }
  await expect(page.locator('.feature-art img')).toBeVisible();
  await expect.poll(() => page.locator('.feature-art img').evaluate(img => img.complete && img.naturalWidth > 0), { timeout: 20000 }).toBe(true);
  await page.screenshot({ path: 'test-results/live/home-desktop.png', fullPage: true });
  await page.setViewportSize({ width: 375, height: 812 });
  await page.screenshot({ path: 'test-results/live/home-mobile.png', fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Tối', exact: true }).click();
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.screenshot({ path: 'test-results/live/home-dark.png', fullPage: true });
  await page.getByRole('button', { name: 'Sáng', exact: true }).click();
  await page.goto('http://127.0.0.1:5173/explore');
  await expect(page.locator('.product-card')).toHaveCount(24);
  const imageHeights = await page.locator('.product-card .product-image').evaluateAll(nodes => nodes.slice(0, 4).map(node => node.getBoundingClientRect().height));
  expect(Math.max(...imageHeights) - Math.min(...imageHeights)).toBeLessThan(1);
  const result = await page.request.get('http://127.0.0.1:5173/api/products?page_size=1');
  const catalog = await result.json();
  expect(catalog.total).toBeGreaterThan(0);
  await mkdir('test-results/live', { recursive: true });
  await page.screenshot({ path: 'test-results/live/catalog-desktop.png', fullPage: false });
  await page.getByRole('searchbox').fill('Mario');
  await page.getByRole('button', { name: 'Tìm kiếm', exact: true }).click();
  await expect(page).toHaveURL(/q=Mario/);
  await expect(page.getByRole('heading', { level: 2, name: /Mario/ })).toBeVisible();
  await expect(page.locator('.product-card').first()).toContainText(/Mario/i);
  await page.locator('.product-link').first().click();
  await expect(page.locator('.detail-info h1')).toContainText(/Mario/i);
  await page.screenshot({ path: 'test-results/live/detail-desktop.png', fullPage: false });
  await page.getByRole('link', { name: 'Về danh sách sản phẩm' }).click();
  await expect(page).toHaveURL(/q=Mario/);
  await expect(page.locator('.product-card').first()).toContainText(/Mario/i);
  await page.setViewportSize({ width: 375, height: 812 });
  await page.getByRole('button', { name: 'Tối', exact: true }).click();
  await page.locator('.product-card').first().scrollIntoViewIfNeeded();
  await page.screenshot({ path: 'test-results/live/catalog-mobile.png', fullPage: false });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(errors).toEqual([]);
  console.log(JSON.stringify({ liveCatalogTotal: catalog.total, search: 'pass', detail: 'pass', backNavigation: 'pass', mobile: 'pass', scriptErrors: errors }));
} finally {
  await browser.close();
}
