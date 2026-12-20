import { test, expect } from '@playwright/test';

test('temas, preferencia y navegación por teclado', async ({ page }) => {
  await page.goto('/');
  const toggle = page.locator('#theme-toggle');
  await expect(toggle).toBeVisible();
  const initial = await page.locator('html').getAttribute('data-theme');
  await toggle.focus(); await page.keyboard.press('Enter');
  const changed = initial === 'light' ? 'dark' : 'light';
  await expect(page.locator('html')).toHaveAttribute('data-theme', changed);
  expect(await page.evaluate(() => localStorage.getItem('phislens-theme'))).toBe(changed);
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', changed);
  await expect(page.locator('.hero-steps, .notice-card')).toHaveCount(0);
  await expect(page.locator('nav a')).toHaveText(['Cómo funciona', 'Analizar', 'Noticias']);
  expect(await page.locator('main > section').evaluateAll(nodes => nodes.map(n => n.id).filter(Boolean).slice(0, 2))).toEqual(['guia', 'analizar']);
  await expect(page.locator('#guia article')).toHaveCount(2);
});

for (const width of [390, 768, 1280]) {
  test(`guía y noticias adaptables a ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    await page.goto('/');
    await expect(page.locator('.hero h1')).toBeVisible();
    await expect(page.locator('nav')).toBeVisible();
    await expect(page.locator('#news-grid .news-item').first()).toBeVisible({ timeout: 30000 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}

test('noticias con imagen del feed y fallback cuando falta o falla', async ({ page }) => {
  await page.route('**/api/v1/cyber-news?**', route => route.fulfill({ json: { items: [
    { title:'Nota con imagen', summary:'', source:'Fuente A', published_at:'2026-12-01T12:00:00Z', categories:['phishing'], url:'https://example.com/a', image_url:'https://example.com/imagen.png' },
    { title:'Nota sin imagen', summary:'', source:'Fuente B', published_at:null, categories:[], url:'https://example.com/b', image_url:null },
  ] } }));
  await page.route('https://example.com/imagen.png', route => route.fulfill({ status:200, contentType:'image/png', body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jB2cAAAAASUVORK5CYII=', 'base64') }));
  await page.goto('/');
  await expect(page.locator('#news-grid .news-item')).toHaveCount(2);
  await expect(page.locator('#news-grid img')).toHaveCount(1);
  await expect(page.locator('#news-grid .news-item-no-image')).toHaveCount(1);
  await expect(page.locator('#news-grid .news-visual')).toHaveCount(1);
  await expect(page.locator('#news-grid time')).toHaveCount(1);
});
