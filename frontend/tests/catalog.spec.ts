import { test, expect } from '@playwright/test';
import { mockApi, product } from './fixtures';

test.beforeEach(async ({ page }) => { await mockApi(page); });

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

test('product cards show USD prices instead of review counts', async ({ page }) => {
  await page.route('**/api/products?**', route => route.fulfill({ json: {
    items: ['14.99', '25.0', '0', null, 'invalid'].map((price, i) => ({ ...product, parent_asin: `PRICE${i}`, price })),
    page: 1, page_size: 24, total: 5, total_pages: 1,
  } }));
  await page.goto('/explore');
  const cards = page.locator('.product-card');
  await expect(cards).toHaveCount(5);
  await expect(cards.nth(0).locator('.product-price')).toHaveText('$14.99 USD');
  await expect(cards.nth(1).locator('.product-price')).toHaveText('$25.00 USD');
  await expect(cards.nth(2).locator('.product-price')).toHaveText('$0.00 USD');
  await expect(cards.nth(3)).toContainText('Chưa có giá');
  await expect(cards.nth(4)).toContainText('Chưa có giá');
  await expect(cards.getByText(/đánh giá/)).toHaveCount(0);
  await page.route('**/api/products/PRICE0', route => route.fulfill({ json: { ...product, parent_asin: 'PRICE0', price: '14.99' } }));
  await cards.first().getByRole('link').click();
  await expect(page.locator('.detail-price strong')).toHaveText('$14.99 USD');
});

test('wide cards preview images on hover and reset on leave', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  const urls = ['https://images.example.test/a.svg', 'https://images.example.test/b.svg'];
  await page.route('https://images.example.test/**', route => route.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect width="100" height="100" fill="purple"/></svg>' }));
  await page.route('**/api/products?*', route => route.fulfill({ json: { items: [{ ...product, image_url: urls[0], image_urls: urls }], page: 1, page_size: 24, total: 1, total_pages: 1 } }));
  await page.goto('/explore');
  const card = page.locator('.product-card');
  const image = card.locator('img');
  await expect(image).toHaveAttribute('src', urls[0]);
  await card.hover();
  await expect(image).toHaveAttribute('src', urls[1], { timeout: 4000 });
  await page.mouse.move(0, 0);
  await expect(image).toHaveAttribute('src', urls[0]);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await card.hover();
  await page.waitForTimeout(1700);
  await expect(image).toHaveAttribute('src', urls[0]);
  await page.mouse.move(0, 0);
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await card.dispatchEvent('pointerenter', { pointerType: 'touch' });
  await page.waitForTimeout(1700);
  await expect(image).toHaveAttribute('src', urls[0]);
});
