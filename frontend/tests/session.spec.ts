import { test, expect } from '@playwright/test';
import { mockApi, popularItems, homeFixture } from './fixtures';

test.beforeEach(async ({ page }) => { await mockApi(page); });

test('recommendations load automatically and demo identity persists across reloads', async ({ page }) => {
  await page.route('**/api/{recommendations,auth,home}**', route => {
    const url = new URL(route.request().url());
    if (url.pathname.endsWith('/auth/settings')) return route.fulfill({ json: { enabled: true } });
    if (url.pathname.endsWith('/auth/users')) return route.fulfill({ json: { users: ['known', 'new'], total: 2, next_offset: null } });
    const user = url.searchParams.get('user_id');
    if (url.pathname.endsWith('/home')) return route.fulfill({ json: user === 'known' ? homeFixture(user) : { sections: [], reason: user ? 'unknown_user' : 'guest' } });
    return route.fulfill({ json: { items: popularItems, strategy: user === 'known' ? 'lightgcn' : null, reason: user === 'known' ? 'known_user' : user ? 'unknown_user' : 'guest' } });
  });
  await page.goto('/');
  const section = page.getByRole('region', { name: 'Khuyến nghị', exact: true });
  await expect(page.getByRole('link', { name: /Recommended Switch game/ })).toBeVisible();
  await page.getByRole('link', { name: 'Tài khoản', exact: true }).click();
  await page.getByRole('button', { name: 'known', exact: true }).click();
  await expect(section.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
  await page.reload();
  await expect(section.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Tài khoản', exact: true })).toHaveCount(0);
  await expect(page.getByRole('img', { name: 'Tài khoản: known', exact: true })).toBeVisible();
  await expect(page.getByText('Đổi người dùng', { exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await page.getByRole('button', { name: 'new', exact: true }).click();
  await expect(page.getByText(/Hồ sơ chưa có trong mô hình/)).toBeVisible();
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(page).toHaveURL('/login');
  await page.getByRole('button', { name: 'known', exact: true }).click();
  await expect(section.getByRole('heading', { name: 'Dành cho bạn' })).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('gameshelf-demo-user'))).toBe('known');
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(page).toHaveURL('/login');
  await expect(page.getByRole('heading', { name: 'Đăng nhập', exact: true })).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('gameshelf-demo-user'))).toBeNull();
  await expect(page.getByRole('img', { name: 'Tài khoản: known', exact: true })).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Đăng nhập', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Đăng xuất', exact: true })).toHaveCount(0);
});

test('login page fits mobile and shows disabled demo without fetching profiles', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  let requestedUsers = false;
  page.on('request', request => { if (request.url().includes('/auth/users')) requestedUsers = true; });
  await page.goto('/explore');
  await page.getByRole('link', { name: 'Tài khoản', exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('heading', { name: 'Đăng nhập', exact: true })).toBeVisible();
  await expect(page.getByText('Đăng nhập demo hiện chưa được bật.')).toBeVisible();
  expect(requestedUsers).toBe(false);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('link', { name: 'Khám phá sản phẩm' }).click();
  await expect(page).toHaveURL(/\/explore$/);
});

test('user picker scrolls inside a bounded list and supports pages without search', async ({ page }) => {
  await page.route('**/api/auth/settings', route => route.fulfill({ json: { enabled: true } }));
  await page.route('**/api/auth/users?**', route => {
    const params = new URL(route.request().url()).searchParams;
    const offset = Number(params.get('offset'));
    return route.fulfill({ json: offset ? { users: ['last'], total: 51, next_offset: null }
      : { users: Array.from({ length: 50 }, (_, i) => `USER${i}`), total: 51, next_offset: 50 } });
  });
  await page.goto('/');
  await page.getByRole('link', { name: 'Tài khoản', exact: true }).click();
  const list = page.getByRole('group', { name: 'Chọn người dùng' });
  await expect(list.getByRole('button')).toHaveCount(50);
  const size = await list.evaluate(el => ({ height: el.clientHeight, scroll: el.scrollHeight }));
  expect(size.height).toBeLessThanOrEqual(240);
  expect(size.scroll).toBeGreaterThan(size.height);
  await page.getByRole('button', { name: 'Sau', exact: true }).click();
  await expect(list.getByRole('button', { name: 'last', exact: true })).toBeVisible();
  await expect(page.locator('.login-panel').getByRole('searchbox')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Sau', exact: true })).toBeDisabled();
  await page.getByRole('button', { name: 'Trước', exact: true }).click();
  await expect(list.getByRole('button')).toHaveCount(50);
  await list.getByRole('button', { name: 'USER0', exact: true }).click();
  await expect(page).toHaveURL(/\/$/);
  expect(await page.evaluate(() => sessionStorage.getItem('gameshelf-demo-user'))).toBe('USER0');
});
