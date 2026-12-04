import { test, expect } from '@playwright/test';
import { mockApi, product } from './fixtures';

test.beforeEach(async ({ page }) => { await mockApi(page); });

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
