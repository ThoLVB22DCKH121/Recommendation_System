import { test, expect } from '@playwright/test';
import { mockApi } from './fixtures';

test.beforeEach(async ({ page }) => { await mockApi(page); });

test('theme persists and mobile layout fits without horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto('/explore');
  await page.getByRole('button', { name: 'Giao diện tối', exact: true }).click();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Giao diện tối', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('link', { name: /Example Switch game/ })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Giao diện tối', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
});

test('theme toggle supports keyboard, persists state and respects reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const toggle = page.getByRole('button', { name: 'Giao diện tối', exact: true });
  await expect(toggle).toHaveCount(1);
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await toggle.focus();
  await page.keyboard.press('Space');
  await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  expect(await page.evaluate(() => localStorage.getItem('gameshelf-theme'))).toBe('dark');
  expect(await toggle.locator('svg *').evaluateAll(nodes => nodes.every(node =>
    getComputedStyle(node).transitionDuration.split(',').every(value => parseFloat(value) === 0)))).toBe(true);
  await page.reload();
  await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  await toggle.focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(toggle).toBeFocused();
});

test('header navigation and actions fit desktop, tablet and mobile', async ({ page }) => {
  await page.goto('/');
  const header = page.locator('.store-header');
  const nav = header.getByRole('navigation', { name: 'Điều hướng chính' });
  await expect(nav).toHaveCount(1);
  await expect(page.locator('.store-sidebar')).toHaveCount(0);
  for (const width of [1440, 960, 390, 320]) {
    await page.setViewportSize({ width, height: 900 });
    await expect(header.getByRole('link', { name: 'GameShelf', exact: true })).toBeVisible();
    await expect(header.getByRole('searchbox', { name: 'Tên sản phẩm' })).toBeVisible();
    await expect(header.getByRole('link', { name: 'Tài khoản', exact: true })).toBeVisible();
    expect(await header.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  await nav.getByRole('link', { name: 'Khám phá' }).click();
  await expect(page).toHaveURL('/explore');
  await expect(nav.getByRole('link', { name: 'Khám phá' })).toHaveAttribute('aria-current', 'page');
});

test('search suggestions submit a keyword and dismiss with Escape or outside focus', async ({ page }) => {
  await page.goto('/');
  const input = page.getByRole('searchbox', { name: 'Tên sản phẩm' });
  const suggestions = page.getByRole('group', { name: 'Gợi ý từ khóa' });
  await input.click();
  await expect(suggestions).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(suggestions).toHaveCount(0);
  await page.getByRole('link', { name: 'Tài khoản', exact: true }).focus();
  await input.focus();
  await suggestions.getByRole('button', { name: 'Nintendo Switch', exact: true }).click();
  await expect(page).toHaveURL(/\/explore\?q=Nintendo\+Switch/);
  await expect(input).toHaveValue('Nintendo Switch');
  await input.fill('');
  await expect(suggestions).toBeVisible();
  await page.getByRole('button', { name: 'Giao diện tối', exact: true }).click();
  await expect(suggestions).toHaveCount(0);
  await page.setViewportSize({ width: 375, height: 812 });
  await input.click();
  const box = await suggestions.boundingBox();
  expect(box!.x).toBeGreaterThanOrEqual(0);
  expect(box!.x + box!.width).toBeLessThanOrEqual(375);
});
