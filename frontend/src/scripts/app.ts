import { describeError, legacyApi, modelStatus, news, normalizedApi, retryable } from "./analysis-api";
import { channels, describe, isChannel, type Confirmation, type Draft, type LegacyDraft, type Mode, type Snapshot } from "./contracts";
import { expired, markPublished, newRecovery, readRecovery, writeRecovery, type Recovery } from "./ocr-recovery";
import { byId, renderLegacyStructure, renderResult, setStatus } from "./result-view";

const MAX_FILE_SIZE = 10 * 1024 * 1024;
const VALID_TYPES = new Set(["image/png", "image/jpeg", "image/webp"]);
const modeControl = byId<HTMLSelectElement>("analysis-contract");
const subject = byId<HTMLInputElement>("subject-input");
const sourceType = byId<HTMLSelectElement>("source-type");
const ocrSubject = byId<HTMLInputElement>("ocr-subject");
const ocrChannel = byId<HTMLSelectElement>("ocr-channel");
const ocrText = byId<HTMLTextAreaElement>("ocr-text");
const modeKey = "phislens-analysis-contract";

let requestVersion = 0;
let busy = false;
let selectedFile: File | null = null;
let previewUrl: string | null = null;
type ImageResult = Extract<Snapshot, { input_type: "image" }>;
type Review = { mode: "v1"; draft: LegacyDraft } | { mode: "normalized-v1"; draft: Draft | ImageResult };
let review: Review | null = null;
let lastImage: { snapshot: ImageResult; payload: Confirmation } | null = null;
let recoverable = readRecovery();
let locked = false;
let invalidSession = false;
let retryAt = 0;
let waitTimer: number | undefined;
let expiryTimer: number | undefined;
let manualSubjectEdited = false;
try {
  if (sessionStorage.getItem(modeKey) === "normalized-v1" || recoverable) modeControl.value = "normalized-v1";
} catch { if (recoverable) modeControl.value = "normalized-v1"; }
const mode = (): Mode => modeControl.value === "normalized-v1" ? "normalized-v1" : "v1";

const themeToggle = byId<HTMLButtonElement>("theme-toggle");
function syncTheme() {
  const light = document.documentElement.dataset.theme === "light";
  themeToggle.setAttribute("aria-pressed", String(light));
  themeToggle.setAttribute("aria-label", light ? "Activar modo oscuro" : "Activar modo claro");
  themeToggle.querySelector("[aria-hidden]")!.textContent = light ? "☾" : "☼";
  themeToggle.querySelector(".theme-label")!.textContent = light ? "Modo oscuro" : "Modo claro";
}
themeToggle.addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("phislens-theme", next); } catch { /* Theme still applies to this page. */ }
  syncTheme();
});
syncTheme();

function activateTab(kind: "text" | "image") {
  for (const name of ["text", "image"] as const) {
    const active = name === kind;
    byId(`${name}-tab`).classList.toggle("is-active", active);
    byId(`${name}-tab`).setAttribute("aria-selected", String(active));
    byId(`${name}-panel`).hidden = !active;
  }
}
byId("text-tab").addEventListener("click", () => activateTab("text"));
byId("image-tab").addEventListener("click", () => activateTab("image"));

function save(record: Recovery | null) {
  recoverable = record;
  const ok = writeRecovery(record);
  byId("ocr-storage-warning").hidden = ok || !record;
  window.clearTimeout(expiryTimer);
  if (record) {
    const deadline = record.replayUntil ?? record.sessionUntil;
    expiryTimer = window.setTimeout(() => {
      if (recoverable !== record) return;
      save(null);
      if (!byId("ocr-recovery").hidden) {
        setStatus("recovery-status", "Ya terminó el plazo de recuperación.", "error");
        if (!review) copyRecoveryText(record.payload.confirmed_text);
      }
      updateControls();
    }, Math.max(0, deadline - Date.now()));
  }
}

function syncManualSubject() {
  const applicable = mode() === "v1" || sourceType.value === "email";
  byId("subject-label").hidden = !applicable;
  subject.disabled = !applicable;
  if (!applicable) {
    subject.value = "";
    manualSubjectEdited = false;
  }
}
sourceType.addEventListener("change", syncManualSubject);
subject.addEventListener("input", () => { manualSubjectEdited = true; });
syncManualSubject();

function updateControls() {
  const canonical = review?.mode === "normalized-v1";
  const email = !canonical || ocrChannel.value === "email";
  const inputsLocked = busy || locked;
  byId("ocr-channel-label").hidden = !canonical;
  byId("ocr-recovery-note").hidden = !canonical;
  ocrChannel.disabled = !canonical || inputsLocked;
  byId("ocr-subject-label").hidden = !email;
  ocrSubject.disabled = !email || inputsLocked;
  ocrText.disabled = inputsLocked;
  const suggestion = review?.mode === "normalized-v1" && review.draft.kind === "draft"
    ? review.draft.ocr.suggested_subject : null;
  const offer = email && suggestion?.availability === "available";
  byId("ocr-suggestion").hidden = !offer;
  byId("ocr-suggestion-text").textContent = offer ? suggestion.value : "";
  byId<HTMLButtonElement>("ocr-accept-subject").disabled = inputsLocked;
  byId<HTMLButtonElement>("confirm-submit").disabled = !review || inputsLocked || invalidSession || (canonical && !isChannel(ocrChannel.value));
  byId<HTMLButtonElement>("ocr-submit").disabled = !selectedFile || inputsLocked;
  byId<HTMLButtonElement>("text-submit").disabled = busy;
  byId<HTMLButtonElement>("recover-confirmation").disabled = busy || !recoverable || Date.now() < retryAt;
  byId<HTMLButtonElement>("edit-confirmation").disabled = busy || locked;
}
ocrChannel.addEventListener("change", () => {
  if (ocrChannel.value !== "email") ocrSubject.value = "";
  updateControls();
});
byId("ocr-accept-subject").addEventListener("click", () => {
  if (review?.mode !== "normalized-v1" || review.draft.kind !== "draft" || ocrChannel.value !== "email") return;
  const suggestion = review.draft.ocr.suggested_subject;
  if (suggestion.availability === "available") ocrSubject.value = suggestion.value;
  ocrSubject.focus();
});

function showReview(entry: Review, prior?: Confirmation) {
  review = entry;
  locked = false;
  invalidSession = false;
  byId("structured-ocr").hidden = true;
  byId("edit-confirmation").hidden = true;
  byId("ocr-detected").hidden = entry.mode === "v1";
  byId<HTMLFormElement>("ocr-review").reset();
  setStatus("confirm-status", "");
  if (entry.mode === "v1") {
    const draft = entry.draft;
    ocrText.value = draft.extracted_text;
    byId("ocr-original").textContent = draft.extracted_text;
    ocrSubject.value = draft.suggested_subject;
    const confidence = Math.round((draft.ocr.mean_confidence || 0) * 100);
    byId("ocr-confidence").textContent = confidence ? `Confianza OCR ${confidence}%` : "Revisión necesaria";
    setStatus("ocr-warnings", draft.warnings.join(" "));
    renderLegacyStructure(draft.structured_data);
  } else {
    const { draft } = entry;
    const detected = draft.ocr.detected_channel;
    ocrChannel.value = draft.kind === "snapshot" ? draft.channel.value : "";
    ocrText.value = draft.kind === "snapshot" && draft.content.confirmed_text.availability === "available"
      ? draft.content.confirmed_text.value : draft.content.original_text.value;
    byId("ocr-original").textContent = draft.content.original_text.value;
    ocrSubject.value = prior?.subject ?? "";
    byId("ocr-detected").textContent = detected.availability === "available"
      ? `Canal sugerido por OCR: ${channels[detected.value]}. Confirma el canal para continuar.`
      : `Canal sugerido por OCR: ${describe(detected)}. Selecciona el canal para continuar.`;
    const confidence = draft.ocr.confidence;
    byId("ocr-confidence").textContent = confidence.availability === "available"
      ? `Confianza OCR ${Math.round(confidence.value * 100)}%` : describe(confidence);
    setStatus("ocr-warnings", draft.ocr.warnings.join(" "));
  }
  byId("ocr-review").hidden = false;
  updateControls();
  byId("ocr-review").scrollIntoView({ behavior: "smooth" });
}

function copyRecoveryText(text: string) {
  byId("recovery-copy-text").textContent = text;
  byId("recovery-copy").hidden = false;
}

function forgetRecovery() {
  byId("recovery-copy").hidden = true;
  byId("recovery-copy-text").textContent = "";
  window.clearTimeout(waitTimer);
  retryAt = 0;
  save(null);
  byId("ocr-recovery").hidden = true;
  setStatus("recovery-status", "");
}
function clearImage() {
  requestVersion++;
  busy = false;
  locked = false;
  invalidSession = false;
  selectedFile = null;
  review = null;
  lastImage = null;
  forgetRecovery();
  byId<HTMLFormElement>("ocr-review").reset();
  byId<HTMLInputElement>("image-input").value = "";
  byId("image-preview").hidden = true;
  byId("drop-zone").hidden = false;
  byId("ocr-review").hidden = true;
  byId("edit-confirmation").hidden = true;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  setStatus("ocr-warnings", "");
  setStatus("confirm-status", "");
  setStatus("image-status", "");
  updateControls();
}
function selectFile(file: File) {
  if (!VALID_TYPES.has(file.type) || file.size > MAX_FILE_SIZE) {
    byId<HTMLInputElement>("image-input").value = "";
    setStatus("image-status", VALID_TYPES.has(file.type) ? "La imagen supera 10 MB." : "Usa una imagen PNG, JPG o WEBP.", "error");
    return;
  }
  clearImage();
  selectedFile = file;
  previewUrl = URL.createObjectURL(file);
  byId<HTMLImageElement>("preview-image").src = previewUrl;
  byId("file-name").textContent = file.name;
  byId("file-size").textContent = `${(file.size / 1024 / 1024).toFixed(2)} MB`;
  byId("image-preview").hidden = false;
  byId("drop-zone").hidden = true;
  setStatus("image-status", "Imagen lista para extraer.", "success");
  updateControls();
}
byId<HTMLInputElement>("image-input").addEventListener("change", event => {
  const file = (event.currentTarget as HTMLInputElement).files?.[0];
  if (file) selectFile(file);
});
byId("remove-image").addEventListener("click", clearImage);
for (const name of ["dragenter", "dragover", "dragleave", "drop"]) byId("drop-zone").addEventListener(name, event => {
  event.preventDefault();
  byId("drop-zone").classList.toggle("is-dragging", name === "dragenter" || name === "dragover");
});
byId("drop-zone").addEventListener("drop", event => {
  const file = (event as DragEvent).dataTransfer?.files[0];
  if (file) selectFile(file);
});

modeControl.addEventListener("change", () => {
  try { sessionStorage.setItem(modeKey, mode()); } catch { /* Selection still applies to this page. */ }
  clearImage();
  byId("resultado").hidden = true;
  setStatus("text-status", "");
  syncManualSubject();
});

function start() {
  busy = true;
  const version = ++requestVersion;
  updateControls();
  return () => version === requestVersion;
}
function finish(current: () => boolean) {
  if (!current()) return;
  busy = false;
  updateControls();
}

byId<HTMLFormElement>("text-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  const message = byId<HTMLTextAreaElement>("message-input").value.trim();
  const channel = sourceType.value;
  if (!message) { setStatus("text-status", "Pega un mensaje antes de analizar.", "error"); return; }
  if (!isChannel(channel)) return;
  const selected = mode();
  const current = start();
  byId("resultado").hidden = true;
  byId("edit-confirmation").hidden = true;
  setStatus("text-status", "Analizando el contenido…", "loading");
  try {
    const result = selected === "v1" ? await legacyApi.text(message, channel, subject.value)
      : await normalizedApi.text(message, channel, manualSubjectEdited ? subject.value : undefined);
    if (!current()) return;
    renderResult(result, current);
    setStatus("text-status", "Análisis completado.", "success");
  } catch (error) { if (current()) setStatus("text-status", describeError(error), "error"); }
  finally { finish(current); }
});

byId<HTMLFormElement>("image-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (!selectedFile || busy || locked) return;
  const selected = mode();
  const current = start();
  setStatus("image-status", "Extrayendo texto de la imagen…", "loading");
  try {
    const next: Review = selected === "v1" ? { mode: "v1", draft: await legacyApi.image(selectedFile) }
      : { mode: "normalized-v1", draft: await normalizedApi.image(selectedFile) };
    if (!current()) return;
    forgetRecovery();
    lastImage = null;
    byId("edit-confirmation").hidden = true;
    byId("resultado").hidden = true;
    showReview(next);
    setStatus("image-status", "Texto extraído. Revísalo antes de continuar.", "success");
  } catch (error) { if (current()) setStatus("image-status", describeError(error), "error"); }
  finally { finish(current); }
});

function offerRecovery(message: string, kind: string, delay = 0) {
  byId("ocr-recovery").hidden = false;
  setStatus("recovery-status", message, kind);
  retryAt = Date.now() + delay;
  window.clearTimeout(waitTimer);
  if (delay) waitTimer = window.setTimeout(updateControls, delay);
  updateControls();
}

async function submitConfirmation(record: Recovery) {
  if (busy || mode() !== "normalized-v1") return;
  if (expired(record)) {
    forgetRecovery();
    locked = false;
    invalidSession = Date.now() >= record.sessionUntil;
    updateControls();
    offerRecovery("El plazo de recuperación venció.", "error");
    if (!review) copyRecoveryText(record.payload.confirmed_text);
    return;
  }
  locked = true;
  save(record);
  const current = start();
  const hadReview = review !== null;
  const statusId = hadReview ? "confirm-status" : "recovery-status";
  setStatus(statusId, "Analizando la transcripción confirmada…", "loading");
  try {
    const result = await normalizedApi.confirm(record.payload);
    if (!current()) return;
    if (result.kind === "confirmation_pending") {
      const message = "La confirmación sigue en curso. Puedes volver a consultar el mismo envío.";
      setStatus(statusId, message, "loading");
      offerRecovery(message, "loading", Math.min(result.retry_after_seconds * 1000, 30_000));
      return;
    }
    if (result.input_type !== "image") return;
    locked = false;
    review = null;
    lastImage = { snapshot: result, payload: record.payload };
    save(markPublished(record, result.ocr.confirmed_at));
    byId("ocr-recovery").hidden = true;
    byId("ocr-review").hidden = true;
    byId("edit-confirmation").hidden = false;
    renderResult(result, current);
    byId("result-warnings").textContent ||= "Confirmación completada.";
  } catch (error) {
    if (!current()) return;
    const message = describeError(error, true);
    setStatus(statusId, message, "error");
    if (retryable(error)) {
      offerRecovery(message, "error");
    } else {
      locked = false;
      invalidSession = error instanceof Error && "status" in error && error.status === 404;
      forgetRecovery();
      if (!hadReview) {
        offerRecovery(message, "error");
        copyRecoveryText(record.payload.confirmed_text);
      }
    }
  } finally { finish(current); }
}

byId<HTMLFormElement>("ocr-review").addEventListener("submit", async event => {
  event.preventDefault();
  if (!review || busy || locked || invalidSession) return;
  const text = ocrText.value;
  if (!text.trim()) { setStatus("confirm-status", "La transcripción no puede estar vacía.", "error"); return; }
  if (review.mode === "normalized-v1") {
    const channel = ocrChannel.value;
    if (!isChannel(channel)) { setStatus("confirm-status", "Confirma el canal primero.", "error"); return; }
    const draft = review.draft;
    const payload: Confirmation = {
      analysis_id: draft.analysis_id, session_id: draft.ocr.session_id,
      expected_content_version: draft.content_version, confirmation_id: crypto.randomUUID(),
      confirmed_channel: channel, confirmed_text: text,
      ...(channel === "email" ? { subject: ocrSubject.value } : {}),
    };
    await submitConfirmation(newRecovery(payload, draft.created_at));
    return;
  }
  const current = start();
  setStatus("confirm-status", "Analizando la transcripción confirmada…", "loading");
  try {
    const result = await legacyApi.confirm(review.draft.analysis_id, text.trim(), ocrSubject.value);
    if (!current()) return;
    renderResult(result, current);
    review = null;
    setStatus("confirm-status", "Análisis completado.", "success");
  } catch (error) { if (current()) setStatus("confirm-status", describeError(error, true), "error"); }
  finally { finish(current); }
});

byId("recover-confirmation").addEventListener("click", () => {
  if (recoverable && Date.now() >= retryAt) void submitConfirmation(recoverable);
});
byId("discard-recovery").addEventListener("click", () => {
  if (busy) return;
  forgetRecovery();
  locked = false;
  setStatus("confirm-status", "Se descartó la recuperación local. Puedes seguir revisando el texto.");
  updateControls();
});
byId("edit-confirmation").addEventListener("click", () => {
  if (!lastImage || mode() !== "normalized-v1" || busy || locked) return;
  activateTab("image");
  const { snapshot, payload } = lastImage;
  showReview({ mode: "normalized-v1", draft: snapshot }, payload);
  if (expired(newRecovery(payload, snapshot.created_at))) {
    invalidSession = true;
    setStatus("confirm-status", "La sesión venció. Puedes conservar el texto y cargar otra captura.", "error");
    updateControls();
  }
});
if (recoverable) {
  save(recoverable);
  activateTab("image");
  offerRecovery("Puedes recuperar la última confirmación enviada desde esta pestaña.", "info");
}
updateControls();

function safeLink(value: string) {
  try { const url = new URL(value); return url.protocol === "https:" ? url.href : "#"; }
  catch { return "#"; }
}
async function loadNews(refresh = false) {
  const button = byId<HTMLButtonElement>("refresh-news");
  button.disabled = true;
  setStatus("news-status", refresh ? "Actualizando fuentes…" : "Cargando noticias…", "loading");
  try {
    const items = await news(refresh);
    byId("news-grid").replaceChildren(...items.map(item => {
      const article = document.createElement("article");
      article.className = "news-item";
      if (item.image_url && safeLink(item.image_url) !== "#") {
        const visual = document.createElement("div");
        visual.className = "news-visual";
        const img = document.createElement("img");
        img.src = safeLink(item.image_url);
        img.alt = "";
        img.loading = "lazy";
        img.addEventListener("error", () => { visual.remove(); article.classList.add("news-item-no-image"); });
        visual.append(img);
        article.append(visual);
      } else article.classList.add("news-item-no-image");
      const meta = document.createElement("div");
      meta.className = "news-meta";
      const source = document.createElement("span");
      source.textContent = item.source;
      meta.append(source);
      if (item.published_at && Number.isFinite(Date.parse(item.published_at))) {
        const date = document.createElement("time");
        date.dateTime = item.published_at;
        date.textContent = new Intl.DateTimeFormat("es", { day: "numeric", month: "short", year: "numeric" }).format(new Date(item.published_at));
        meta.append(date);
      }
      const title = document.createElement("h3");
      title.textContent = item.title;
      article.append(meta, title);
      if (item.categories?.[0]) {
        const category = document.createElement("small");
        category.textContent = item.categories[0];
        article.append(category);
      }
      const link = document.createElement("a");
      link.href = safeLink(item.url);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Leer noticia original ↗";
      article.append(link);
      return article;
    }));
    setStatus("news-status", `${items.length} noticias disponibles.`, "success");
  } catch {
    setStatus("news-status", "No fue posible cargar las noticias. El analizador puede seguir utilizándose.", "error");
  } finally { button.disabled = false; }
}
byId("refresh-news").addEventListener("click", () => void loadNews(true));
void loadNews();

byId("reset-analysis").addEventListener("click", () => {
  clearImage();
  byId<HTMLFormElement>("text-form").reset();
  manualSubjectEdited = false;
  syncManualSubject();
  byId("resultado").hidden = true;
  byId("analyzed-text").textContent = "";
  byId("result-original").textContent = "";
  setStatus("text-status", "");
  activateTab("text");
  byId("message-input").focus();
});

void modelStatus().then(model => {
  byId("model-badge").textContent = model ? `${model} · experimental` : "Modelo no disponible";
}).catch(() => { byId("model-badge").textContent = "Backend no disponible"; });
