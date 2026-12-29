import { test as base } from "@playwright/test";

export { expect } from "@playwright/test";

// Isolate news from analysis tests. Analysis, OCR and persistence use the real local API.
export const test = base.extend({
  page: async ({ page }, use) => {
    await page.route("**/api/v1/cyber-news?**", route => route.fulfill({
      json: { items: [{ title: "Noticia de prueba", source: "Fuente de prueba", url: "https://example.org/noticia" }] },
    }));
    await use(page);
  },
});

