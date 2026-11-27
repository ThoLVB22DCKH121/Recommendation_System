const { createRequire } = require('node:module');
const { resolve } = require('node:path');
const { pathToFileURL } = require('node:url');
const { writeFileSync } = require('node:fs');
const assert = require('node:assert/strict');
const load = createRequire('C:/Users/thole/AppData/Roaming/npm/noop.js');
const puppeteer = load('puppeteer-core');

(async () => {
  const browser = await puppeteer.launch({
    executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true,
  });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.setViewport({ width: 1024, height: 900 });
    await page.evaluateOnNewDocument(() => {
      window.openai = { setWidgetState: async state => { window.savedPreviewState = state; } };
    });
    await page.goto(pathToFileURL(resolve('work/interface-demo/game-shelf.html')).href);
    assert.equal(await page.$$eval('#gs-grid article', nodes => nodes.length), 4);
    await page.type('#gs-search', 'Minecraft');
    for (const theme of ['light', 'dark']) {
      await page.click(`[data-theme-choice="${theme}"]`);
      assert.equal(await page.$eval('#game-shelf', node => node.dataset.theme), theme);
      assert.equal(await page.evaluate(() => window.savedPreviewState.privateContent.theme), theme);
      assert.equal(await page.$eval('#gs-search', node => node.value), 'Minecraft');
      assert.equal(await page.$eval(`[data-theme-choice="${theme}"]`, node => node.getAttribute('aria-pressed')), 'true');
    }
    assert.equal(await page.$$eval('#gs-grid article', nodes => nodes.length), 1);
    await page.click('#gs-grid [data-product]');
    assert.match(await page.$eval('#gs-detail-title', node => node.textContent), /Minecraft/);
    assert.equal(await page.$eval('#gs-detail', node => node.hidden), false);
    await page.click('#gs-close');
    assert.equal(await page.$eval('#gs-detail', node => node.hidden), true);
    await page.type('#gs-search', 'doesnotexist');
    assert.equal(await page.$eval('#gs-empty', node => node.hidden), false);
    await page.click('#gs-reset');
    assert.equal(await page.$$eval('#gs-grid article', nodes => nodes.length), 4);
    for (const theme of ['light', 'dark']) {
      await page.click(`[data-theme-choice="${theme}"]`);
      for (const width of [320, 375, 736, 1024]) {
        await page.setViewport({ width, height: 900 });
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      }
      await page.screenshot({ path: `work/interface-demo/.hallmark/shots/preview-${theme}.png`, fullPage: true });
    }
    assert.deepEqual(errors, []);
    await page.setViewport({ width: 1024, height: 900 });
    await page.screenshot({ path: 'work/interface-demo/.hallmark/shots/preview-1024.png', fullPage: true });
    const report = { themeToggleAndSave: 'pass', search: 'pass', detail: 'pass', emptyAndReset: 'pass', widths: [320,375,736,1024], scriptErrors: errors };
    writeFileSync('work/interface-demo/.hallmark/interaction-check.json', JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
