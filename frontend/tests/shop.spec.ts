import { test, expect } from '@playwright/test';
import { mockApi, product } from './fixtures';
import { cartTotal, priceCents } from '../src/shop/ShopProvider';

const priced = { ...product, price: '14.99' };
test.beforeEach(async ({ page }) => {
  await mockApi(page);
  await page.route('**/api/products?**', route => route.fulfill({ json: { items: [priced], page: 1, page_size: 24, total: 1, total_pages: 1 } }));
  await page.route('**/api/products/TEST001', route => route.fulfill({ json: priced }));
});

test('money totals use cents and missing prices cannot be purchased', async ({ page }) => {
  expect(priceCents(null)).toBeNull();
  expect(priceCents('invalid')).toBeNull();
  expect(priceCents('0')).toBe(0);
  expect(cartTotal([{ product: { ...product, price: '0.10' }, quantity: 3 }])).toBe(30);
  await page.route('**/api/products?**', route => route.fulfill({ json: { items: [product], page: 1, page_size: 24, total: 1, total_pages: 1 } }));
  await page.goto('/explore');
  await expect(page.getByRole('button', { name: 'Chưa có giá', exact: true })).toBeDisabled();
  await page.getByRole('button', { name: 'Lưu yêu thích' }).click();
  await page.getByRole('link', { name: 'Yêu thích', exact: true }).first().click();
  await expect(page.locator('.product-card')).toHaveCount(1);
  await page.reload();
  await expect(page.locator('.product-card')).toHaveCount(1);
  await page.getByRole('button', { name: 'Bỏ yêu thích' }).click();
  await expect(page.getByText('Dành chỗ cho món đồ bạn thích')).toBeVisible();
});

test('cart quantity, checkout, confirmation and order history persist', async ({ page }) => {
  await page.goto('/explore');
  await page.getByRole('button', { name: 'Thêm vào giỏ', exact: true }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Đã cập nhật giỏ hàng.' })).toBeVisible();
  await page.getByRole('link', { name: 'Giỏ hàng', exact: true }).click();
  await page.getByRole('button', { name: 'Tăng số lượng' }).click();
  await expect(page.locator('.summary-total')).toContainText('$29.98');
  await page.reload();
  await expect(page.locator('.quantity-control span')).toHaveText('2');
  await page.getByRole('link', { name: 'Tiến hành đặt hàng' }).click();
  await page.getByRole('button', { name: 'Xác nhận đơn mô phỏng' }).click();
  await expect(page).toHaveURL(/checkout$/);
  await page.getByLabel('Họ và tên').fill('Khách mô phỏng');
  await page.getByLabel('Tỉnh / Thành phố').fill('Hà Nội');
  await page.getByLabel('Địa chỉ mô phỏng').fill('12 Phố Demo');
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: 'Xác nhận đơn mô phỏng' }).dblclick();
  await expect(page.getByRole('heading', { name: 'Đã tạo đơn mô phỏng' })).toBeVisible();
  await expect(page.locator('.summary-total')).toContainText('$29.98');
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Đã tạo đơn mô phỏng' })).toBeVisible();
  await page.getByRole('link', { name: 'Xem đơn hàng', exact: true }).click();
  await expect(page.locator('.order-row')).toHaveCount(1);
  await page.getByRole('link', { name: 'Giỏ hàng', exact: true }).click();
  await expect(page.getByText('Giỏ hàng đang chờ bạn')).toBeVisible();
});

test('shopping data stays with each demo profile', async ({ page }) => {
  await page.route('**/api/auth/settings', route => route.fulfill({ json: { enabled: true } }));
  await page.route('**/api/auth/users?**', route => route.fulfill({ json: { users: ['known', 'other'], total: 2, next_offset: null } }));
  await page.goto('/login');
  await page.getByRole('button', { name: 'known', exact: true }).click();
  await page.goto('/explore');
  await page.getByRole('button', { name: 'Thêm vào giỏ', exact: true }).click();
  await page.getByRole('button', { name: 'Lưu yêu thích' }).click();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await page.getByRole('button', { name: 'other', exact: true }).click();
  await page.getByRole('link', { name: 'Giỏ hàng', exact: true }).click();
  await expect(page.getByText('Giỏ hàng đang chờ bạn')).toBeVisible();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await page.getByRole('button', { name: 'known', exact: true }).click();
  await page.getByRole('link', { name: 'Giỏ hàng', exact: true }).click();
  await expect(page.locator('.cart-row')).toHaveCount(1);
  await page.getByRole('button', { name: `Xóa ${product.title}` }).click();
  await expect(page.getByText('Giỏ hàng đang chờ bạn')).toBeVisible();
});

test('new pages fit mobile and missing order has a recovery link', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto('/products/TEST001');
  await page.getByRole('button', { name: 'Thêm vào giỏ', exact: true }).click();
  for (const path of ['/cart', '/checkout', '/favorites', '/account', '/orders/missing']) {
    await page.goto(path);
    await expect(page.locator('main h1')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  await expect(page.getByRole('heading', { name: 'Không tìm thấy đơn hàng' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Về tài khoản' })).toHaveAttribute('href', '/account');
});
