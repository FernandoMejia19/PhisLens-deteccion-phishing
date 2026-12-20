import { test, expect } from '@playwright/test';
import { resolve } from 'node:path';
import { mkdir, writeFile } from 'node:fs/promises';

const evidence = resolve('..', 'docs', 'evidence', 'sender');
test.beforeEach(async ({ page }) => { await mkdir(evidence, { recursive: true }); await page.goto('/'); });

for (const item of [
  { name: 'ecuador', type: 'whatsapp', message: 'Remitente: +593991234567\nMensaje: Revisa https://example.com', expected: 'Ecuador' },
  { name: 'email-typo', type: 'email', message: 'De: avisos@examp1e.com\nAsunto: Aviso\nMensaje: Revisa https://example.com', expected: 'Señales sospechosas detectadas' },
  { name: 'phone-unavailable', type: 'whatsapp', message: 'Mensaje: Hola, nos vemos mañana.', expected: 'No determinado' },
]) {
  test(`backend y pantalla reales: ${item.name}`, async ({ page }) => {
    await page.locator('#source-type').selectOption(item.type);
    await page.locator('#message-input').fill(item.message);
    const pending = page.waitForResponse(r => r.url().endsWith('/analyze/text') && r.request().method() === 'POST');
    await page.locator('#text-submit').click();
    const response = await pending; expect(response.status()).toBe(200);
    const result = await response.json();
    await writeFile(resolve(evidence, `${item.name}.json`), JSON.stringify(result, null, 2));
    await expect(page.locator('#sender-analysis')).toContainText(item.expected);
    await expect(page.locator('#multilayer-content')).toContainText('RF-012 · análisis del contenido');
    await expect(page.locator('#multilayer-content')).toContainText('Análisis de URLs');
    if (item.type === 'email') {
      await expect(page.locator('#sender-analysis')).toContainText('SPF: No consultado');
      await expect(page.locator('#sender-analysis')).toContainText('Análisis DNS no realizado');
    }
    await page.locator('#multilayer-result').screenshot({ path: resolve(evidence, `${item.name}.png`) });
  });
}

for (const fixture of [
  { name: 'whatsapp-ocr', file: 'ocr-phishing/data/ejwpp.jpg', expected: 'País o región probable: No determinado' },
  { name: 'email-ocr', file: 'ocr-phishing/data/ejcorreo.png', expected: 'Información insuficiente' },
  { name: 'pilot-whatsapp', file: 'datos_recolectados/spw.png', expected: 'Ecuador' },
  { name: 'pilot-email', file: 'datos_recolectados/spc.png', expected: 'Sintaxis: No válida' },
  { name: 'pilot-email-corrected', file: 'datos_recolectados/spc.png', expected: 'Dominio: seguridad-banco-ejemplo.com' },
]) {
  test(`captura original y OCR real: ${fixture.name}`, async ({ page }) => {
    await page.locator('#image-tab').click();
    await page.locator('#image-input').setInputFiles(resolve('..', fixture.file));
    const pendingOcr = page.waitForResponse(r => r.url().endsWith('/analyze/image'));
    await page.locator('#ocr-submit').click();
    const ocrResponse = await pendingOcr; expect(ocrResponse.status()).toBe(200);
    const ocr = await ocrResponse.json();
    await writeFile(resolve(evidence, `${fixture.name}-extraction.json`), JSON.stringify(ocr, null, 2));
    if (fixture.name === 'pilot-email-corrected') {
      // User-confirmation path: restore the dot visible in the original image.
      // Raw OCR remains saved separately; the image is never modified.
      await page.locator('#ocr-text').fill(ocr.extracted_text.replace('alertas@seguridad-banco-ejemplo com', 'alertas@seguridad-banco-ejemplo.com'));
    }
    const pending = page.waitForResponse(r => r.url().endsWith('/analyze/image/confirm'));
    await page.locator('#confirm-submit').click();
    const response = await pending; expect(response.status()).toBe(200);
    const result = await response.json();
    await writeFile(resolve(evidence, `${fixture.name}.json`), JSON.stringify(result, null, 2));
    await expect(page.locator('#sender-analysis')).toBeVisible();
    await expect(page.locator('#sender-analysis')).toContainText(fixture.expected);
    await page.locator('#multilayer-result').screenshot({ path: resolve(evidence, `${fixture.name}.png`) });
  });
}
