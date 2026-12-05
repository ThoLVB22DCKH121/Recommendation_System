import { test, expect } from '@playwright/test';
import { mockApi, product, homeFixture } from './fixtures';

test.beforeEach(async ({ page }) => { await mockApi(page); });

test('personalized list paginates, preserves the return page and resets after changing user', async ({ page }) => {
  await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
  await page.route('**/api/{recommendations,auth,home}**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/auth/settings')) return route.fulfill({ json: { enabled: true } });
    if (url.pathname.endsWith('/auth/users')) return route.fulfill({ json: { users: ['known', 'other'], total: 2, next_offset: null } });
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
