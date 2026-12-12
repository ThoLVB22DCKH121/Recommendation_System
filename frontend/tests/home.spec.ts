import { test, expect } from '@playwright/test';
import { mockApi, product, popularItems } from './fixtures';
import { groupTitles } from '../src/products/catalogGroups';

test.beforeEach(async ({ page }) => { await mockApi(page); });

test('home shelves open the catalog and detail returns home', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Khám phá thế giới chơi của bạn.' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Khám phá ngay' })).toHaveAttribute('href', '/explore');
  await page.getByRole('link', { name: /Recommended Switch game/ }).click();
  await page.getByRole('link', { name: 'Về danh sách sản phẩm' }).click();
  await expect(page).toHaveURL('/');
  await page.getByRole('region', { name: 'Game Nintendo Switch', exact: true }).getByRole('link', { name: 'Xem tất cả' }).click();
  await expect(page).toHaveURL(/\/explore\?group=switch$/);
  await expect(page.getByRole('heading', { name: 'Game Nintendo Switch' })).toBeVisible();
  await page.getByRole('navigation', { name: 'Điều hướng chính' }).getByRole('link', { name: 'Trang chủ' }).click();
  await expect(page).toHaveURL('/');
  await page.getByRole('searchbox', { name: 'Tên sản phẩm' }).fill('Switch');
  await page.getByRole('searchbox', { name: 'Tên sản phẩm' }).press('Enter');
  await expect(page).toHaveURL(/\/explore\?q=Switch/);
  await page.goto('/?q=Switch');
  await expect(page).toHaveURL(/\/explore\?q=Switch/);
});

test('home handles failures and fits mobile with scrollable shelves', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  let failed = true;
  await page.route('**/api/products?group=switch&page_size=8', route => route.fulfill(failed
    ? { status: 503, json: { detail: 'unavailable' } }
    : { json: { items: popularItems.slice(3), page: 1, page_size: 8, total: 1, total_pages: 1 } }));
  await page.goto('/');
  const shelf = page.getByRole('region', { name: 'Game Nintendo Switch', exact: true });
  await expect(page.getByRole('alert')).toContainText('Chưa tải được sản phẩm trong danh mục');
  failed = false;
  await page.getByRole('button', { name: 'Thử lại', exact: true }).click();
  await expect(shelf.getByRole('link', { name: /Recommended Switch game/ })).toBeVisible();
  await page.reload();
  await expect(shelf).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('guest home shows catalog products without recommendations', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('link', { name: /Recommended Switch game/ })).toBeVisible();
  await expect(page.locator('.product-card')).toHaveCount(1);
});

test('guest home loads catalog shelves without calling the recommendation feed', async ({ page }) => {
  const paths = new Set<string>();
  page.on('request', request => {
    const url = new URL(request.url());
    if (url.pathname.startsWith('/api/')) paths.add(url.pathname + url.search);
  });
  await page.goto('/');
  await expect(page.getByRole('region', { name: 'Game Nintendo Switch', exact: true }).locator('.product-card')).toHaveCount(1);
  await expect(page.locator('.product-shelf')).toHaveCount(1);
  await expect(page.locator('.product-card .product-link')).toHaveAttribute('href', '/products/REC001');
  expect([...paths].sort()).toEqual(['/api/auth/settings', ...Object.keys(groupTitles).map(group => `/api/products?group=${group}&page_size=8`)].sort());
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect(page.locator('.store-feature')).toHaveCount(0);
});

test('shelf arrows move one product and stop at each edge without a scrollbar', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.route('**/api/products?group=switch&page_size=8', route => route.fulfill({ json: {
    items: Array.from({ length: 8 }, (_, i) => ({ ...product, parent_asin: `ARROW${i}` })),
    page: 1, page_size: 8, total: 8, total_pages: 1,
  } }));
  await page.goto('/');
  const shelf = page.getByRole('region', { name: 'Game Nintendo Switch', exact: true });
  const track = shelf.locator('.shelf-track');
  const previous = shelf.getByRole('button', { name: 'Sản phẩm trước', exact: true });
  const next = shelf.getByRole('button', { name: 'Sản phẩm tiếp theo', exact: true });
  await expect(next).toBeEnabled();
  await expect(previous).toBeDisabled();
  expect(await track.evaluate(el => getComputedStyle(el).scrollbarWidth)).toBe('none');
  const controlsBox = await shelf.locator('.shelf-arrows').boundingBox();
  const trackBox = await track.boundingBox();
  expect(controlsBox!.y + controlsBox!.height).toBeLessThanOrEqual(trackBox!.y);

  const visibleCards = () => track.evaluate(el => {
    const bounds = el.getBoundingClientRect();
    return Array.from(el.children).filter(child => {
      const card = child.getBoundingClientRect();
      return card.left >= bounds.left - 1 && card.right <= bounds.right + 1;
    }).map(child => child.querySelector('a')?.getAttribute('href'));
  });
  await expect.poll(visibleCards).toEqual(Array.from({ length: 5 }, (_, i) => `/products/ARROW${i}`));
  const step = await track.evaluate(el => el.children[1].getBoundingClientRect().left - el.children[0].getBoundingClientRect().left);
  await next.click();
  await expect.poll(() => track.evaluate(el => el.scrollLeft)).toBeGreaterThan(step - 6);
  expect(await track.evaluate(el => el.scrollLeft)).toBeLessThan(step + 6);
  await expect(previous).toBeEnabled();
  await expect.poll(visibleCards).toEqual(Array.from({ length: 5 }, (_, i) => `/products/ARROW${i + 1}`));
  for (let i = 0; i < 8; i++) {
    const position = await track.evaluate(el => ({ left: el.scrollLeft, max: el.scrollWidth - el.clientWidth }));
    if (position.left >= position.max - 1) break;
    await next.click();
    await expect.poll(() => track.evaluate(el => el.scrollLeft)).toBeGreaterThan(position.left);
  }
  await expect(next).toBeDisabled();
  for (let i = 0; i < 8; i++) {
    const position = await track.evaluate(el => el.scrollLeft);
    if (position <= 1) break;
    await previous.click();
    await expect.poll(() => track.evaluate(el => el.scrollLeft)).toBeLessThan(position);
  }
  await expect(previous).toBeDisabled();
  await page.setViewportSize({ width: 375, height: 812 });
  await next.focus();
  await page.keyboard.press('Enter');
  await expect(previous).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('signed-in home keeps catalog shelves when recommendations fail', async ({ page }) => {
  await page.addInitScript(() => sessionStorage.setItem('gameshelf-demo-user', 'known'));
  await page.route('**/api/auth/settings', route => route.fulfill({ json: { enabled: true } }));
  let failed = false;
  await page.route('**/api/recommendations?**', route => route.fulfill(failed
    ? { status: 503, json: { detail: 'unavailable' } }
    : { json: { items: [product], reason: 'known_user', strategy: 'lightgcn', has_more: false } }));
  await page.goto('/');
  await expect(page.getByRole('region', { name: 'Khuyến nghị', exact: true })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Game Nintendo Switch', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Khám phá thế giới chơi của bạn.' })).toHaveCount(1);
  failed = true;
  await page.reload();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByRole('region', { name: 'Game Nintendo Switch', exact: true })).toBeVisible();
});
