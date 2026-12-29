import { execFile, spawn } from "node:child_process";
import { basename, dirname, resolve } from "node:path";
import { once } from "node:events";
import { promisify } from "node:util";
import type { Page } from "@playwright/test";
import { expect, test } from "./fixtures";
import { isConfirmation, isDraft, isSnapshot, object } from "../src/scripts/contracts";

const api = "http://127.0.0.1:8001";
const canonical = "?contract=normalized-v1";
const confirmPath = "/api/v1/analyze/image/confirm";
const confirmationUrl = api + confirmPath + canonical;
const python = resolve("..", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const capture = (name: string) => resolve("..", "ocr-phishing", "data", name);

function testEnv() {
  const path = process.env.PHISLENS_E2E_OCR_DB;
  if (!path || !basename(dirname(path)).startsWith("phislens-e2e-")) throw new Error("Se requiere la base temporal de Playwright.");
  return { ...process.env, PHISLENS_OCR_DB: path, PYTHONDONTWRITEBYTECODE: "1" };
}

async function withTestDatabase(program: string, argument: object) {
  return promisify(execFile)(python, ["-B", "-c", program, JSON.stringify(argument)], {
    cwd: resolve(".."), env: testEnv(), timeout: 45000,
  });
}

async function lockDatabase() {
  const process = spawn(python, ["-B", "-u", "-c", `
import os, sqlite3, sys
with sqlite3.connect(os.environ["PHISLENS_OCR_DB"]) as db:
    db.execute("BEGIN IMMEDIATE")
    print("locked", flush=True)
    sys.stdin.read()
    db.rollback()
`], { env: testEnv() });
  const done = once(process, "exit");
  try {
    const line = await Promise.race([
      once(process.stdout, "data").then(([data]) => String(data).trim()),
      done.then(() => { throw new Error("No se pudo reservar SQLite para la prueba."); }),
    ]);
    expect(line).toBe("locked");
  } catch (error) {
    process.kill();
    throw error;
  }
  return async () => { process.stdin.end(); await done; };
}

async function image(page: Page, file: string) {
  await page.goto("/");
  await page.locator("#analysis-contract").selectOption("normalized-v1");
  await page.locator("#image-tab").click();
  await page.locator("#image-input").setInputFiles(capture(file));
  const upload = page.waitForResponse(r => r.url() === api + "/api/v1/analyze/image" + canonical);
  await page.locator("#ocr-submit").click();
  const response = await upload;
  expect(response.status()).toBe(200);
  const data: unknown = await response.json();
  if (!isDraft(data)) throw new Error("Se esperaba un borrador real de OCR.");
  await expect(page.locator("#ocr-text")).toHaveValue(data.content.original_text.value);
  await expect(page.locator("#resultado")).toBeHidden();
  await expect(page.locator("#ocr-subject")).toBeDisabled();
  await expect(page.locator("#confirm-submit")).toBeDisabled();
  return data;
}

function confirmedResponse(page: Page) {
  return page.waitForResponse(r => r.url() === confirmationUrl && r.request().method() === "POST");
}

test("OCR real de correo, borrado de asunto, replay al recargar y corrección de versión", async ({ page }) => {
  const draft = await image(page, "ejcorreo.png");
  await page.locator("#ocr-channel").selectOption("email");
  await expect(page.locator("#ocr-subject")).toBeEnabled();
  await expect(page.locator("#ocr-subject")).toHaveValue("");
  await page.locator("#ocr-subject").fill("Texto provisional");
  await page.locator("#ocr-subject").fill("");
  const text = "From: Equipo <equipo@example.org>\nAsunto: https://descartado.example.org\nMensaje: Revisa https://vigente.example.org";
  await page.locator("#ocr-text").fill(text);
  const confirm = confirmedResponse(page);
  await page.locator("#confirm-submit").click();
  const first = await confirm;
  expect(first.status()).toBe(200);
  const payload: unknown = first.request().postDataJSON();
  if (!isConfirmation(payload)) throw new Error("Solicitud de confirmación inválida.");
  expect(payload).toMatchObject({
    analysis_id: draft.analysis_id, session_id: draft.ocr.session_id, expected_content_version: 1,
    confirmed_channel: "email", subject: "", confirmed_text: text,
  });
  const snapshot: unknown = await first.json();
  if (!isSnapshot(snapshot)) throw new Error("Respuesta sin snapshot.");
  expect(snapshot.content.subject).toMatchObject({ availability: "not_provided", reason: "cleared" });
  await expect(page.locator("#multilayer-content")).toContainText("equipo@example.org");
  await expect(page.locator("#multilayer-content")).toContainText("vigente.example.org");
  await expect(page.locator("#multilayer-content")).toContainText("Se borró en la revisión");
  await expect(page.locator("#multilayer-content")).toContainText("Extracción automática");
  await expect(page.locator("#multilayer-content")).not.toContainText("descartado.example.org");
  await expect(page.locator("#result-original")).toHaveText(draft.content.original_text.value);
  await expect(page.locator("#analyzed-text")).toHaveText("Revisa https://vigente.example.org");

  await page.reload();
  await expect(page.locator("#recovery-status")).toContainText("recuperar");
  const replay = confirmedResponse(page);
  await page.locator("#recover-confirmation").click();
  const resumed = await replay;
  expect(resumed.status()).toBe(200);
  expect(resumed.request().postDataJSON()).toEqual(payload);
  expect(await resumed.json()).toEqual(snapshot);
  await expect(page.locator("#resultado")).toBeVisible();

  await page.locator("#edit-confirmation").click();
  await page.locator("#ocr-subject").fill("Asunto confirmado por el usuario");
  const correction = confirmedResponse(page);
  await page.locator("#confirm-submit").click();
  const next = await correction;
  expect(next.status()).toBe(200);
  expect(next.request().postDataJSON()).toMatchObject({
    session_id: payload.session_id, expected_content_version: snapshot.content_version,
    subject: "Asunto confirmado por el usuario",
  });
  expect(next.request().postDataJSON().confirmation_id).not.toBe(payload.confirmation_id);
  const updated: unknown = await next.json();
  if (!isSnapshot(updated)) throw new Error("Corrección sin snapshot.");
  expect(updated.content_version).toBe(snapshot.content_version + 1);
  await expect(page.locator("#multilayer-content")).toContainText("Asunto confirmado por el usuario");

  await page.reload();
  await expect(page.locator("#recover-confirmation")).toBeEnabled();
  await withTestDatabase(`
import json, os, sqlite3, sys
with sqlite3.connect(os.environ["PHISLENS_OCR_DB"]) as db:
    db.execute("UPDATE analyses SET expires_at = 0 WHERE id = ?", (json.loads(sys.argv[1])["id"],))
`, { id: draft.analysis_id });
  const expiredReplay = confirmedResponse(page);
  await page.locator("#recover-confirmation").click();
  expect((await expiredReplay).status()).toBe(404);
  await page.getByText("Copiar texto de la confirmación", { exact: true }).click();
  await expect(page.locator("#recovery-copy-text")).toHaveText(text);
  await expect(page.locator("#resultado")).toBeHidden();
});

test("OCR real de WhatsApp, canal corregido sin asunto y reputación optativa desactivada", async ({ page }) => {
  await image(page, "ejwpp.jpg");
  await page.locator("#ocr-channel").selectOption("email");
  await page.locator("#ocr-subject").fill("Este asunto no corresponde");
  await page.locator("#ocr-channel").selectOption("whatsapp");
  await expect(page.locator("#ocr-subject")).toBeDisabled();
  await page.locator("#ocr-text").fill("Remitente: Contacto <+593991234567>\nMensaje: Consulta https://ejemplo.org");
  const confirmed = confirmedResponse(page);
  await page.locator("#confirm-submit").click();
  const response = await confirmed;
  expect(response.status()).toBe(200);
  expect(response.request().postDataJSON()).not.toHaveProperty("subject");
  const snapshot: unknown = await response.json();
  if (!isSnapshot(snapshot)) throw new Error("Respuesta sin snapshot.");
  expect(snapshot.content.subject).toMatchObject({ availability: "not_applicable" });
  await expect(page.locator("#sender-analysis")).toContainText("Contacto");
  await expect(page.locator("#sender-analysis")).toContainText("+593991234567");
  await expect(page.locator("#multilayer-content")).toContainText("No consultada");
  const reputation = page.waitForResponse(r => r.url() === api + "/api/v1/analyze/urls");
  await page.getByRole("button", { name: "Autorizar consulta de estas URLs" }).click();
  const check = await reputation;
  expect(check.status()).toBe(200);
  expect(check.request().postDataJSON()).toEqual({ urls: ["https://ejemplo.org"], consent: true });
  await expect(page.locator("#multilayer-content")).toContainText("Proveedor no disponible");
});

test("texto canónico conserva remitente, procedencia y disponibilidad", async ({ page }) => {
  await page.goto("/");
  await page.locator("#analysis-contract").selectOption("normalized-v1");
  await expect(page.locator("#subject-input")).toBeDisabled();
  await page.locator("#source-type").selectOption("email");
  await page.locator("#message-input").fill("From: remitente@example.org\nSubject: Aviso\n\nPersona citada <citado@example.net>.");
  const result = page.waitForResponse(r => r.url() === api + "/api/v1/analyze/text" + canonical);
  await page.locator("#text-submit").click();
  const response = await result;
  expect(response.status()).toBe(200);
  expect(response.request().postDataJSON()).not.toHaveProperty("subject");
  await expect(page.locator("#sender-analysis")).toContainText("remitente@example.org");
  await expect(page.locator("#sender-analysis")).not.toContainText("Persona citada");
  await expect(page.locator("#multilayer-content")).toContainText("Persona citada");
  await expect(page.locator("#multilayer-content")).toContainText("Asunto: Aviso");
});

test("202 y 503 reales mantienen la clave y permiten recuperar la misma confirmación", async ({ page }) => {
  const draft = await image(page, "ejcorreo.png");
  await page.locator("#ocr-channel").selectOption("general");
  await page.locator("#ocr-text").fill("Confirma este aviso.");
  await page.route(confirmationUrl, async route => {
    await withTestDatabase(`
import sys
from backend.app.schemas.normalized import NormalizedConfirmationRequest
from backend.app.services.ocr_store import Reservation, get_ocr_store
assert isinstance(get_ocr_store().reserve_confirmation(NormalizedConfirmationRequest.model_validate_json(sys.argv[1])), Reservation)
`, route.request().postDataJSON());
    await route.continue();
  }, { times: 1 });
  const first = confirmedResponse(page);
  await page.locator("#confirm-submit").click();
  const pending = await first;
  expect(pending.status()).toBe(202);
  const payload: unknown = pending.request().postDataJSON();
  if (!isConfirmation(payload)) throw new Error("Identificador de confirmación no disponible.");
  await expect(page.locator("#recovery-status")).toContainText("sigue en curso");

  const unlock = await lockDatabase();
  try {
    const retry = confirmedResponse(page);
    await page.locator("#recover-confirmation").click();
    const unavailable = await retry;
    expect(unavailable.status()).toBe(503);
    expect(unavailable.request().postDataJSON()).toEqual(payload);
    await expect(page.locator("#recovery-status")).toContainText("Problema temporal");
  } finally { await unlock(); }

  await withTestDatabase(`
import json, os, sqlite3, sys
with sqlite3.connect(os.environ["PHISLENS_OCR_DB"]) as db:
    db.execute("UPDATE reservations SET lease_until = 0 WHERE analysis_id = ?", (json.loads(sys.argv[1])["id"],))
`, { id: draft.analysis_id });
  const retry = confirmedResponse(page);
  await page.locator("#recover-confirmation").click();
  const recovered = await retry;
  expect(recovered.status()).toBe(200);
  expect(recovered.request().postDataJSON()).toEqual(payload);
  await expect(page.locator("#resultado")).toBeVisible();
});

test("422, 409 y 404 reales conservan la transcripción y explican el problema", async ({ page }) => {
  const draft = await image(page, "ejwpp.jpg");
  const text = "Transcripción corregida de WhatsApp.";
  await page.locator("#ocr-channel").selectOption("whatsapp");
  await page.locator("#ocr-text").fill(text);
  await page.route(confirmationUrl, route => route.continue({
    postData: { ...route.request().postDataJSON(), expected_content_version: 0 },
  }), { times: 1 });
  const validation = confirmedResponse(page);
  await page.locator("#confirm-submit").click();
  expect((await validation).status()).toBe(422);
  await expect(page.locator("#confirm-status")).toContainText("Revisa los datos");

  await page.route(confirmationUrl, async route => {
    const other = await route.fetch({
      postData: { ...route.request().postDataJSON(), confirmation_id: "otra-confirmacion" },
    });
    expect(other.status()).toBe(200);
    await route.continue();
  }, { times: 1 });
  const conflict = confirmedResponse(page);
  await page.locator("#confirm-submit").click();
  expect((await conflict).status()).toBe(409);
  await expect(page.locator("#confirm-status")).toContainText("El análisis cambió");
  await expect(page.locator("#ocr-text")).toHaveValue(text);

  await withTestDatabase(`
import json, os, sqlite3, sys
with sqlite3.connect(os.environ["PHISLENS_OCR_DB"]) as db:
    db.execute("UPDATE analyses SET expires_at = 0 WHERE id = ?", (json.loads(sys.argv[1])["id"],))
`, { id: draft.analysis_id });
  const expiration = confirmedResponse(page);
  await page.locator("#confirm-submit").click();
  const expired = await expiration;
  expect(expired.status()).toBe(404);
  const error: unknown = await expired.json();
  expect(object(error) && object(error.error) && error.error.code).toBe("ocr_session_not_found");
  await expect(page.locator("#confirm-status")).toContainText("venció");
  await expect(page.locator("#ocr-review")).toBeVisible();
  await expect(page.locator("#ocr-text")).toHaveValue(text);
  await expect(page.locator("#confirm-submit")).toBeDisabled();
});

