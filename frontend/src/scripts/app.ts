const API_URL = (import.meta.env.PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
const MAX_FILE_SIZE = 10 * 1024 * 1024;
const VALID_TYPES = new Set(["image/png", "image/jpeg", "image/webp"]);

type Indicator = { code: string; title: string; detail: string; evidence: string[] };
type Result = { original_text: string; prediction: { label: string; phishing_score: number; legitimate_score: number; score_notice: string }; indicators: Indicator[]; explanation: string; recommendations: string[]; experimental_notice: string };
type OcrResult = { analysis_id: string; extracted_text: string; suggested_subject: string; ocr: { mean_confidence?: number }; warnings: string[] };
type NewsItem = { title: string; summary: string; url: string; source: string; published_at?: string | null };

const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const setStatus = (id: string, message: string, kind = "") => { const el = byId(id); el.textContent = message; el.dataset.kind = kind; };
const apiError = async (response: Response, fallback: string) => { const body = await response.json().catch(() => ({})); return body?.error?.message || body?.detail || fallback; };

function activateTab(kind: "text" | "image") {
  for (const name of ["text", "image"] as const) {
    const active = name === kind;
    byId(`${name}-tab`).classList.toggle("is-active", active);
    byId(`${name}-tab`).setAttribute("aria-selected", String(active));
    (byId(`${name}-panel`) as HTMLDivElement).hidden = !active;
  }
}
byId("text-tab").addEventListener("click", () => activateTab("text"));
byId("image-tab").addEventListener("click", () => activateTab("image"));

function renderResult(result: Result) {
  const phishing = result.prediction.label === "possible_phishing";
  const phishingPercent = result.prediction.phishing_score * 100;
  const legitimatePercent = result.prediction.legitimate_score * 100;
  const banner = byId("result-banner");
  banner.dataset.result = phishing ? "danger" : "clear";
  byId("result-title").textContent = phishing ? "Posible phishing" : "Sin indicios de phishing según B3";
  byId("result-explanation").textContent = result.explanation;
  byId("phishing-score").textContent = `${phishingPercent.toFixed(1)}%`;
  byId("phishing-value").textContent = `${phishingPercent.toFixed(1)}%`;
  byId("legitimate-value").textContent = `${legitimatePercent.toFixed(1)}%`;
  (byId("phishing-progress") as HTMLProgressElement).value = phishingPercent;
  (byId("legitimate-progress") as HTMLProgressElement).value = legitimatePercent;
  byId("score-notice").textContent = result.prediction.score_notice;
  byId("experimental-notice").textContent = result.experimental_notice;
  byId("analyzed-text").textContent = result.original_text;
  const indicatorList = byId("indicator-list");
  indicatorList.replaceChildren();
  if (!result.indicators.length) {
    const empty = document.createElement("p"); empty.className = "empty"; empty.textContent = "No se detectaron indicadores concretos de la lista evaluada."; indicatorList.append(empty);
  } else result.indicators.forEach((item) => {
    const card = document.createElement("div"); card.className = "indicator";
    const title = document.createElement("strong"); title.textContent = item.title;
    const detail = document.createElement("p"); detail.textContent = item.detail;
    const evidence = document.createElement("small"); evidence.textContent = `Coincidencias: ${item.evidence.join(", ")}`;
    card.append(title, detail, evidence); indicatorList.append(card);
  });
  const recommendations = byId("recommendation-list");
  recommendations.replaceChildren(...result.recommendations.map((value) => { const li = document.createElement("li"); li.textContent = value; return li; }));
  const section = byId("resultado"); (section as HTMLElement).hidden = false; section.scrollIntoView({ behavior: "smooth", block: "start" });
}

byId<HTMLFormElement>("text-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = byId<HTMLTextAreaElement>("message-input").value.trim();
  if (!message) { setStatus("text-status", "Pega un mensaje antes de analizar.", "error"); return; }
  const button = byId<HTMLButtonElement>("text-submit"); button.disabled = true; setStatus("text-status", "Analizando el contenido con B3…", "loading");
  try {
    const response = await fetch(`${API_URL}/api/v1/analyze/text`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ subject: byId<HTMLInputElement>("subject-input").value, message, source_type: byId<HTMLSelectElement>("source-type").value }) });
    if (!response.ok) throw new Error(await apiError(response, "No fue posible analizar el texto."));
    renderResult(await response.json()); setStatus("text-status", "Análisis completado.", "success");
  } catch (error) { setStatus("text-status", error instanceof Error ? error.message : "No fue posible conectar con el backend.", "error"); }
  finally { button.disabled = false; }
});

let selectedFile: File | null = null;
let previewUrl: string | null = null;
let pendingOcr: OcrResult | null = null;
function clearImage() { selectedFile = null; pendingOcr = null; byId<HTMLInputElement>("image-input").value = ""; byId<HTMLButtonElement>("ocr-submit").disabled = true; byId<HTMLDivElement>("image-preview").hidden = true; byId<HTMLLabelElement>("drop-zone").hidden = false; byId<HTMLFormElement>("ocr-review").hidden = true; if (previewUrl) URL.revokeObjectURL(previewUrl); previewUrl = null; setStatus("image-status", ""); }
function selectFile(file: File) {
  if (!VALID_TYPES.has(file.type)) { clearImage(); setStatus("image-status", "Usa una imagen PNG, JPG o WEBP.", "error"); return; }
  if (file.size > MAX_FILE_SIZE) { clearImage(); setStatus("image-status", "La imagen supera 10 MB.", "error"); return; }
  selectedFile = file; if (previewUrl) URL.revokeObjectURL(previewUrl); previewUrl = URL.createObjectURL(file);
  byId<HTMLImageElement>("preview-image").src = previewUrl; byId("file-name").textContent = file.name; byId("file-size").textContent = `${(file.size / 1024 / 1024).toFixed(2)} MB`;
  byId<HTMLDivElement>("image-preview").hidden = false; byId<HTMLLabelElement>("drop-zone").hidden = true; byId<HTMLButtonElement>("ocr-submit").disabled = false; setStatus("image-status", "Imagen lista para extraer.", "success");
}
byId<HTMLInputElement>("image-input").addEventListener("change", (event) => { const file = (event.currentTarget as HTMLInputElement).files?.[0]; if (file) selectFile(file); });
byId("remove-image").addEventListener("click", clearImage);
for (const name of ["dragenter", "dragover", "dragleave", "drop"]) byId("drop-zone").addEventListener(name, (event) => { event.preventDefault(); byId("drop-zone").classList.toggle("is-dragging", name === "dragenter" || name === "dragover"); });
byId("drop-zone").addEventListener("drop", (event) => { const file = (event as DragEvent).dataTransfer?.files[0]; if (file) selectFile(file); });

byId<HTMLFormElement>("image-form").addEventListener("submit", async (event) => {
  event.preventDefault(); if (!selectedFile) return;
  const button = byId<HTMLButtonElement>("ocr-submit"); button.disabled = true; setStatus("image-status", "Extrayendo texto de la imagen…", "loading");
  const form = new FormData(); form.append("image", selectedFile);
  try {
    const response = await fetch(`${API_URL}/api/v1/analyze/image`, { method: "POST", body: form });
    if (!response.ok) throw new Error(await apiError(response, "No fue posible leer la imagen."));
    pendingOcr = await response.json(); byId<HTMLTextAreaElement>("ocr-text").value = pendingOcr!.extracted_text; byId<HTMLInputElement>("ocr-subject").value = pendingOcr!.suggested_subject || "";
    const confidence = Math.round((pendingOcr!.ocr.mean_confidence || 0) * 100); byId("ocr-confidence").textContent = confidence ? `Confianza OCR ${confidence}%` : "Revisión necesaria";
    byId<HTMLFormElement>("ocr-review").hidden = false; setStatus("image-status", "Texto extraído. Revísalo antes de continuar.", "success"); byId("ocr-review").scrollIntoView({ behavior: "smooth" });
  } catch (error) { setStatus("image-status", error instanceof Error ? error.message : "No fue posible conectar con el backend.", "error"); }
  finally { button.disabled = false; }
});

byId<HTMLFormElement>("ocr-review").addEventListener("submit", async (event) => {
  event.preventDefault(); if (!pendingOcr) return;
  const text = byId<HTMLTextAreaElement>("ocr-text").value.trim(); if (!text) { setStatus("confirm-status", "La transcripción no puede estar vacía.", "error"); return; }
  const button = byId<HTMLButtonElement>("confirm-submit"); button.disabled = true; setStatus("confirm-status", "Analizando la transcripción confirmada…", "loading");
  try {
    const response = await fetch(`${API_URL}/api/v1/analyze/image/confirm`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ analysis_id: pendingOcr.analysis_id, confirmed_text: text, subject: byId<HTMLInputElement>("ocr-subject").value }) });
    if (!response.ok) throw new Error(await apiError(response, "No fue posible analizar la transcripción."));
    renderResult(await response.json()); pendingOcr = null; setStatus("confirm-status", "Análisis completado.", "success");
  } catch (error) { setStatus("confirm-status", error instanceof Error ? error.message : "No fue posible conectar con el backend.", "error"); }
  finally { button.disabled = false; }
});

function safeLink(value: string) { try { const url = new URL(value); return url.protocol === "https:" ? url.href : "#"; } catch { return "#"; } }
async function loadNews(refresh = false) {
  const button = byId<HTMLButtonElement>("refresh-news"); button.disabled = true; setStatus("news-status", refresh ? "Actualizando fuentes…" : "Cargando noticias…", "loading");
  try { const response = await fetch(`${API_URL}/api/v1/cyber-news?limit=6&refresh=${refresh}`); if (!response.ok) throw new Error(); const data = await response.json(); const grid = byId("news-grid"); grid.replaceChildren(...(data.items || []).map((item: NewsItem) => { const article = document.createElement("article"); const source = document.createElement("span"); source.textContent = item.source; const title = document.createElement("h3"); title.textContent = item.title; const summary = document.createElement("p"); summary.textContent = item.summary; const link = document.createElement("a"); link.href = safeLink(item.url); link.target = "_blank"; link.rel = "noopener noreferrer"; link.textContent = "Leer fuente →"; article.append(source, title, summary, link); return article; })); setStatus("news-status", `${data.items?.length || 0} noticias disponibles.`, "success"); }
  catch { setStatus("news-status", "No fue posible cargar las noticias. El analizador puede seguir utilizándose.", "error"); }
  finally { button.disabled = false; }
}
byId("refresh-news").addEventListener("click", () => loadNews(true));
loadNews();
