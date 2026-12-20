import { test, expect } from "@playwright/test";
import { resolve } from "node:path";

test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("#model-badge")).toHaveText("RF-012 · experimental");
});

const messages = [
  { name: "mensaje legítimo ficticio", intended: 0, subject: "Reunión de proyecto", text: "La reunión del proyecto será mañana a las diez en el aula habitual." },
  { name: "mensaje phishing ficticio", intended: 1, subject: "Urgente: cuenta suspendida", text: "Su cuenta bancaria ha sido bloqueada. Verifica tu contraseña y código de seguridad inmediatamente en https://acceso.example.com para evitar la suspensión." },
];
for (const fixture of messages) {
  test(fixture.name, async ({ page }, testInfo) => {
    await page.locator("#subject-input").fill(fixture.subject);
    await page.locator("#message-input").fill(fixture.text);
    const responsePromise = page.waitForResponse(r => r.url().endsWith("/api/v1/analyze/text") && r.request().method() === "POST");
    await page.locator("#text-submit").click();
    const response = await responsePromise;
    expect(response.status()).toBe(200);
    const result = await response.json();
    expect(result.model.model_id).toBe("RF-012");
    expect(result.prediction.threshold).toBe(0.5);
    expect(result.prediction.phishing_score).toBeGreaterThanOrEqual(0);
    expect(result.prediction.phishing_score).toBeLessThanOrEqual(1);
    await expect(page.locator("#resultado")).toBeVisible();
    await expect(page.locator("#phishing-value")).toHaveText(`${(result.prediction.phishing_score * 100).toFixed(1)}%`);
    await expect(page.locator("#analyzed-text")).toHaveText(fixture.text);
    // Functional success is independent of scientific correctness. Record every error.
    await testInfo.attach("resultado-funcional", { contentType: "application/json", body: JSON.stringify({
      intended_class: fixture.intended, predicted_class: result.prediction.predicted_class,
      classification_correct: fixture.intended === result.prediction.predicted_class,
      score: result.prediction.phishing_score, model: result.model, processing_ms: result.processing_ms,
    }, null, 2) });
    await page.locator("#reset-analysis").click();
    await expect(page.locator("#resultado")).toBeHidden();
    await expect(page.locator("#message-input")).toHaveValue("");
  });
}

for (const fixture of [{ name: "correo", file: "ejcorreo.png" }, { name: "WhatsApp", file: "ejwpp.jpg" }]) {
  test(`captura de ${fixture.name}: OCR real y confirmación`, async ({ page }, testInfo) => {
    await page.locator("#image-tab").click();
    await page.locator("#image-input").setInputFiles(resolve("..", "ocr-phishing", "data", fixture.file));
    const ocrResponse = page.waitForResponse(r => r.url().endsWith("/api/v1/analyze/image"));
    await page.locator("#ocr-submit").click();
    const extracted = await ocrResponse;
    expect(extracted.status()).toBe(200);
    const ocr = await extracted.json();
    expect(ocr.extracted_text.trim().length).toBeGreaterThan(0);
    await expect(page.locator("#ocr-review")).toBeVisible();
    await expect(page.locator("#ocr-text")).toHaveValue(ocr.extracted_text);
    const responsePromise = page.waitForResponse(r => r.url().endsWith("/api/v1/analyze/image/confirm"));
    await page.locator("#confirm-submit").click();
    const response = await responsePromise;
    expect(response.status()).toBe(200);
    const result = await response.json();
    expect(result.model.model_id).toBe("RF-012");
    expect(result.input_type).toBe("image");
    expect(result.ocr.status).toBe("confirmed");
    expect(result.analysis_id).toBe(ocr.analysis_id);
    await expect(page.locator("#resultado")).toBeVisible();
    await expect(page.locator("#analyzed-text")).toHaveText(ocr.extracted_text);
    await testInfo.attach("resultado-funcional", { contentType: "application/json", body: JSON.stringify({
      fixture: fixture.name, ocr_characters: ocr.extracted_text.length, ocr_status: result.ocr.status,
      predicted_class: result.prediction.predicted_class, score: result.prediction.phishing_score,
      model: result.model, processing_ms: result.processing_ms,
    }, null, 2) });
    await page.locator("#reset-analysis").click();
    await expect(page.locator("#resultado")).toBeHidden();
    await expect(page.locator("#ocr-review")).toBeHidden();
  });
}

test("entrada vacía no envía análisis", async ({ page }) => {
  let requests = 0;
  page.on("request", r => { if (r.url().includes("/analyze/text")) requests++; });
  await page.locator("#text-submit").click();
  await expect(page.locator("#text-status")).toHaveText("Pega un mensaje antes de analizar.");
  expect(requests).toBe(0);
});
