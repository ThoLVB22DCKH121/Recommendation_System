import { test, expect } from '@playwright/test';
import { mockApi, product } from './fixtures';

test.beforeEach(async ({ page }) => { await mockApi(page); });

test('detail gallery zoom supports image selection, keyboard navigation and focus return', async ({ page }) => {
  await page.route('https://images.example.test/**', route => route.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600"><rect width="600" height="600" fill="#aaccee"/></svg>' }));
  await page.route('**/api/products/TEST001', route => route.fulfill({ json: { ...product,
    images: [{ hi_res: 'invalid', large: 'https://images.example.test/2.svg' }, { large: 'https://images.example.test/3.svg' }, { variant: 'MAIN', large: 'https://images.example.test/1.svg' }],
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

test('detail long content expands and layout fits mobile in the light interface', async ({ page }) => {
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
  await expect(page.getByRole('heading', { name: 'Điểm nổi bật' })).toHaveCount(0);
  await expect(page.getByText('Missing', { exact: true })).toHaveCount(0);
  await page.getByText('Xem thêm 2 thông số', { exact: true }).click();
  await expect(page.getByText('Giá trị 8', { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('detail omits missing metadata and disables gallery motion when requested', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.route('**/api/products/TEST001', route => route.fulfill({ json: { ...product,
    images: [], description: [], features: [], details: {}, store: null,
  } }));
  await page.goto('/products/TEST001');
  await expect(page.getByRole('heading', { name: product.title })).toBeVisible();
  await expect(page.getByText('Chưa có ảnh', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Phóng to ảnh sản phẩm' })).toHaveCount(0);
  await expect(page.locator('.detail-bottom, .detail-highlights, .detail-price, .store-line')).toHaveCount(0);
});

test('detail shows one category and keeps store and platform only in specifications', async ({ page }) => {
  await page.goto('/products/TEST001');
  await expect(page.locator('.detail-tags span')).toHaveCount(1);
  await expect(page.locator('.detail-tags')).toHaveText('Nintendo Switch');
  await expect(page.locator('.detail-info')).not.toContainText('Cửa hàng');
  await expect(page.getByText('Platform', { exact: true })).toHaveCount(1);
  const specifications = page.getByRole('region', { name: 'Thông tin chi tiết', exact: true });
  await expect(specifications.getByText('Cửa hàng', { exact: true })).toBeVisible();
  await expect(specifications.getByText('Example', { exact: true })).toBeVisible();
});

test('reviews load by product ID, paginate and reset page when filtering', async ({ page }) => {
  await page.goto('/products/TEST001');
  await page.getByRole('link', { name: /Xem đánh giá/ }).click();
  const section = page.getByRole('region', { name: 'Đánh giá sản phẩm', exact: true });
  await expect(section.locator('.review-card')).toHaveCount(5);
  await expect(section.locator('.review-score strong')).toHaveText('4,5');
  await expect(section.locator('.review-summary')).toContainText('12 đánh giá trong dữ liệu Amazon');
  await expect(section.getByText('Đã mua hàng', { exact: true })).toHaveCount(1);
  await expect(section.getByText('<script>không chạy</script>', { exact: true })).toBeVisible();
  await section.getByRole('button', { name: 'Đánh giá sau' }).click();
  await expect(section.getByRole('heading', { name: 'Review 6', exact: true })).toBeVisible();
  const request = page.waitForRequest(request => request.url().includes('/TEST001/reviews?') && request.url().includes('rating=5'));
  await section.getByRole('button', { name: '5 sao', exact: true }).click();
  expect(new URL((await request).url()).searchParams.get('page')).toBe('1');
  await expect(section.locator('.review-card')).toHaveCount(1);
  await expect(section.locator('.review-score strong')).toHaveText('4,5');
  await section.getByRole('button', { name: '1 sao', exact: true }).click();
  await expect(section.getByText('Chưa có nhận xét 1 sao.')).toBeVisible();
  await section.getByRole('button', { name: 'Xem tất cả đánh giá' }).click();
  await expect(section.locator('.review-card')).toHaveCount(5);
  await page.setViewportSize({ width: 375, height: 812 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await section.screenshot({ path: 'test-results/product-reviews-mobile.png' });
});

test('review request failure is isolated from product details and can be retried', async ({ page }) => {
  await page.route('**/api/products/TEST001/reviews?**', route => route.fulfill({ status: 503, json: { detail: 'unavailable' } }));
  await page.goto('/products/TEST001');
  await expect(page.getByRole('heading', { name: product.title, exact: true })).toBeVisible();
  await expect(page.getByText('Chưa tải được đánh giá sản phẩm.')).toBeVisible();
  await page.unroute('**/api/products/TEST001/reviews?**');
  await page.getByRole('button', { name: 'Thử lại đánh giá' }).click();
  await expect(page.locator('.review-card')).toHaveCount(5);
});

test('reviews do not invent a score when source has no ratings', async ({ page }) => {
  await page.route('**/api/products/TEST001', route => route.fulfill({ json: { ...product, rating_number: 0, average_rating: 0 } }));
  await page.goto('/products/TEST001');
  await expect(page.getByRole('heading', { name: 'Chưa có đánh giá trong nguồn' })).toBeVisible();
  await expect(page.locator('.review-score')).toHaveCount(0);
});
