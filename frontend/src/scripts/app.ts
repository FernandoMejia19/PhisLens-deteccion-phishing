const API_URL = (import.meta.env.PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
import { renderSender } from './sender-view';
const MAX_FILE_SIZE = 10 * 1024 * 1024;
const VALID_TYPES = new Set(["image/png", "image/jpeg", "image/webp"]);

type Indicator = { code: string; title: string; detail: string; evidence: string[] };
type Result = { model: { model_id: string; version: string; sha256: string }; processing_ms: number; warnings: string[]; original_text: string; structured_extraction?: Record<string, unknown>; multilayer?: any; prediction: { label: string; phishing_score: number; legitimate_score: number; score_notice: string }; indicators: Indicator[]; explanation: string; recommendations: string[]; experimental_notice: string };
type OcrResult = { analysis_id: string; extracted_text: string; normalized_text: string; suggested_subject: string; structured_data: Record<string, unknown>; ocr: { mean_confidence?: number }; warnings: string[] };
type NewsItem = { title: string; summary: string; url: string; source: string; published_at?: string | null; image_url?: string | null; categories?: string[] };

const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const themeToggle = byId<HTMLButtonElement>('theme-toggle');
function syncTheme() { const light = document.documentElement.dataset.theme === 'light'; themeToggle.setAttribute('aria-pressed', String(light)); themeToggle.setAttribute('aria-label', light ? 'Activar modo oscuro' : 'Activar modo claro'); themeToggle.querySelector('[aria-hidden]')!.textContent = light ? '☾' : '☼'; themeToggle.querySelector('.theme-label')!.textContent = light ? 'Modo oscuro' : 'Modo claro'; }
themeToggle.addEventListener('click', () => { const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'; document.documentElement.dataset.theme = next; try { localStorage.setItem('phislens-theme', next); } catch {} syncTheme(); }); syncTheme();
const setStatus = (id: string, message: string, kind = "") => { const el = byId(id); el.textContent = message; el.dataset.kind = kind; };
let requestVersion = 0;
const apiError = async (response: Response, fallback: string) => { const body = await response.json().catch(() => ({})); return body?.error?.message || body?.detail || fallback; };
const listValue = (value: unknown): string[] => Array.isArray(value) ? value.filter((item) => item != null && String(item).trim()).map(String) : value == null ? [] : [String(value)];
function addCards(containerId: string, fields: Array<[string, unknown]>) { const container = byId(containerId); container.replaceChildren(); let count = 0; fields.forEach(([title, value]) => { const values = listValue(value); if (!values.length) return; const item = document.createElement("article"); item.className = "structured-card"; const heading = document.createElement("strong"); heading.textContent = title; item.append(heading); values.forEach((text) => { const p = document.createElement("p"); p.textContent = text; item.append(p); }); container.append(item); count++; }); if (!count) { const empty = document.createElement("p"); empty.className = "structured-empty"; empty.textContent = "No identificado en la imagen."; container.append(empty); } }
function renderStructured(data: Record<string, any>, result = false) { const general = data.general_information || {}; const identified = data.identified_data || {}; const message = data.message || {}; byId(result ? "structured-result" : "structured-ocr").hidden = false; if (!result) { const summary = byId("structured-summary"); summary.replaceChildren(); [
  `Tipo detectado: ${data.content_type || "No identificado"}`, data.extraction_status === "completed" ? "Extracción completada" : "Extracción parcial"].forEach((text) => { const span = document.createElement("span"); span.textContent = text; summary.append(span); });
  addCards("structured-general", [["Remitente", general.sender_name], ["Correo del remitente", general.sender_email], ["Destinatario", general.recipient], ["Asunto", general.subject], ["Fecha", general.date], ["Hora", general.time]]); addCards("structured-data", [["Personas", identified.people], ["Instituciones", identified.institutions], ["Teléfonos", identified.phone_numbers], ["Correos", identified.email_addresses], ["Identificaciones", identified.identification_numbers], ["Montos", identified.monetary_amounts], ["Códigos", identified.verification_codes], ["Referencias", identified.reference_numbers], ["Otros datos", identified.other]]); addCards("structured-message", [["Saludo", message.greeting], ["Cuerpo", message.body], ["Acciones solicitadas", message.requested_actions], ["Advertencias", message.warnings], ["Despedida", message.closing], ["Firma", message.signature]]); addCards("structured-links", [["Enlaces detectados", (data.links || []).map((item: any) => `${item.original_url} · dominio: ${item.domain}`)], ["Adjuntos", (data.attachments || []).map((item: any) => item.filename || item.name || item)]]); } else addCards("result-structured-content", [["Tipo de contenido", data.content_type], ["Remitente", general.sender_name], ["Correo", general.sender_email], ["Asunto", general.subject], ["Datos identificados", listValue(identified.email_addresses).concat(listValue(identified.phone_numbers), listValue(identified.verification_codes))], ["Enlaces", (data.links || []).map((item: any) => item.original_url)], ["Acciones", message.requested_actions]]); }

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
  byId("result-title").textContent = phishing ? "Posible phishing" : `Sin indicios de phishing según ${result.model.model_id}`;
  byId("model-badge").textContent = `${result.model.model_id} · experimental`;
  byId("model-details").textContent = `Modelo ${result.model.model_id} · versión ${result.model.version} · ${result.processing_ms.toFixed(0)} ms`;
  byId("result-warnings").textContent = result.warnings.join(" ");
  const layers = result.multilayer; const layerSection = byId("multilayer-result"); layerSection.hidden = !layers;
  if (layers) { const sender = layers.sender || {}; const content = layers.content || {};
    addCards("multilayer-content", [["Asunto", content.subject], ["Texto enviado a RF-012", content.text], ["RF-012 · análisis del contenido", `${result.prediction.label} · puntuación ${result.prediction.phishing_score}`]]);
    byId('multilayer-content').prepend(renderSender(sender));
    const urlPanel = document.createElement('article'); urlPanel.className = 'structured-card';
    const urlHeading = document.createElement('h3'); urlHeading.textContent = 'Análisis de URLs'; urlPanel.append(urlHeading);
    const urlItems = layers.urls?.items || [];
    const labels: Record<string, string> = { malicious: 'Amenaza reportada por Google (posible sitio peligroso)', no_threat_found: 'Sin detecciones conocidas; no demuestra seguridad', not_queried: 'No consultada', unavailable: 'Proveedor no disponible', error: 'Error de consulta' };
    const results = document.createElement('div');
    const drawUrls = (items: any[]) => { results.replaceChildren(); for (const item of items) {
      const p = document.createElement('p'); p.textContent = `${item.original_url}\nDominio: ${item.domain || 'no identificado'} · Protocolo: ${item.protocol || 'no identificado'} · Ruta: ${item.path || '/'}\n${labels[item.reputation] || item.reputation}\nCaracterísticas: ${(item.suspicious_features || []).join(', ') || 'ninguna identificada'}\nFuente: ${item.source || 'no consultada'} · ${item.checked_at || ''}\n${(item.limitations || []).join(' ')}`; results.append(p);
    } };
    drawUrls(urlItems); if (!urlItems.length) results.textContent = 'No se detectaron URLs.'; urlPanel.append(results);
    if (urlItems.length) {
      const notice = document.createElement('p'); notice.textContent = 'Consultar comparte las URLs completas con Google. Pueden contener datos privados. Google puede omitir amenazas o reportar sitios por error. No se envían el correo ni la imagen.';
      const advisory = document.createElement('a'); advisory.href = 'https://safebrowsing.google.com/'; advisory.textContent = 'Información de Google Safe Browsing'; advisory.target = '_blank'; advisory.rel = 'noopener noreferrer';
      const button = document.createElement('button'); button.type = 'button'; button.className = 'button button-secondary'; button.textContent = 'Autorizar consulta de estas URLs';
      button.addEventListener('click', async () => { const version = requestVersion; button.disabled = true;
        try { const response = await fetch(`${API_URL}/api/v1/analyze/urls`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({urls: urlItems.slice(0,20).map((i: any) => i.original_url), consent: true}) });
          if (!response.ok) throw new Error(); const data = await response.json(); if (version === requestVersion) drawUrls(data.items);
        } catch { if (version === requestVersion) notice.textContent = 'No fue posible consultar reputación. El resultado RF-012 sigue disponible.'; }
        finally { button.disabled = false; }
      });
      urlPanel.append(notice, advisory, button);
    }
    byId('multilayer-content').append(urlPanel);
  }
  if (result.structured_extraction) renderStructured(result.structured_extraction, true); else byId("structured-result").hidden = true;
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
  const version = ++requestVersion; byId("resultado").hidden = true;
  const button = byId<HTMLButtonElement>("text-submit"); button.disabled = true; setStatus("text-status", "Analizando el contenido…", "loading");
  try {
    const response = await fetch(`${API_URL}/api/v1/analyze/text`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ subject: byId<HTMLInputElement>("subject-input").value, message, source_type: byId<HTMLSelectElement>("source-type").value }) });
    if (version !== requestVersion) return;
    if (!response.ok) throw new Error(await apiError(response, "No fue posible analizar el texto."));
    const result = await response.json();
    if (version !== requestVersion) return;
    renderResult(result); setStatus("text-status", "Análisis completado.", "success");
  } catch (error) { if (version !== requestVersion) return; setStatus("text-status", error instanceof Error ? error.message : "No fue posible conectar con el backend.", "error"); }
  finally { button.disabled = false; }
});

let selectedFile: File | null = null;
let previewUrl: string | null = null;
let pendingOcr: OcrResult | null = null;
function clearImage() { requestVersion++; byId<HTMLFormElement>("ocr-review").reset(); setStatus("ocr-warnings", ""); setStatus("confirm-status", ""); selectedFile = null; pendingOcr = null; byId<HTMLInputElement>("image-input").value = ""; byId<HTMLButtonElement>("ocr-submit").disabled = true; byId<HTMLDivElement>("image-preview").hidden = true; byId<HTMLLabelElement>("drop-zone").hidden = false; byId<HTMLFormElement>("ocr-review").hidden = true; if (previewUrl) URL.revokeObjectURL(previewUrl); previewUrl = null; setStatus("image-status", ""); }
function selectFile(file: File) {
  if (!VALID_TYPES.has(file.type)) { clearImage(); setStatus("image-status", "Usa una imagen PNG, JPG o WEBP.", "error"); return; }
  if (file.size > MAX_FILE_SIZE) { clearImage(); setStatus("image-status", "La imagen supera 10 MB.", "error"); return; }
  clearImage(); selectedFile = file; if (previewUrl) URL.revokeObjectURL(previewUrl); previewUrl = URL.createObjectURL(file);
  byId<HTMLImageElement>("preview-image").src = previewUrl; byId("file-name").textContent = file.name; byId("file-size").textContent = `${(file.size / 1024 / 1024).toFixed(2)} MB`;
  byId<HTMLDivElement>("image-preview").hidden = false; byId<HTMLLabelElement>("drop-zone").hidden = true; byId<HTMLButtonElement>("ocr-submit").disabled = false; setStatus("image-status", "Imagen lista para extraer.", "success");
}
byId<HTMLInputElement>("image-input").addEventListener("change", (event) => { const file = (event.currentTarget as HTMLInputElement).files?.[0]; if (file) selectFile(file); });
byId("remove-image").addEventListener("click", clearImage);
for (const name of ["dragenter", "dragover", "dragleave", "drop"]) byId("drop-zone").addEventListener(name, (event) => { event.preventDefault(); byId("drop-zone").classList.toggle("is-dragging", name === "dragenter" || name === "dragover"); });
byId("drop-zone").addEventListener("drop", (event) => { const file = (event as DragEvent).dataTransfer?.files[0]; if (file) selectFile(file); });

byId<HTMLFormElement>("image-form").addEventListener("submit", async (event) => {
  event.preventDefault(); if (!selectedFile) return;
  const version = ++requestVersion; byId("resultado").hidden = true;
  const button = byId<HTMLButtonElement>("ocr-submit"); button.disabled = true; setStatus("image-status", "Extrayendo texto de la imagen…", "loading");
  pendingOcr = null; byId<HTMLFormElement>("ocr-review").hidden = true;
  const form = new FormData(); form.append("image", selectedFile);
  try {
    const response = await fetch(`${API_URL}/api/v1/analyze/image`, { method: "POST", body: form });
    if (version !== requestVersion) return;
    if (!response.ok) throw new Error(await apiError(response, "No fue posible leer la imagen."));
    const extracted = await response.json();
    if (version !== requestVersion) return;
    pendingOcr = extracted; byId<HTMLTextAreaElement>("ocr-text").value = pendingOcr!.extracted_text; byId<HTMLElement>("ocr-original").textContent = pendingOcr!.extracted_text; byId<HTMLInputElement>("ocr-subject").value = pendingOcr!.suggested_subject || "";
    renderStructured(pendingOcr!.structured_data);
    const confidence = Math.round((pendingOcr!.ocr.mean_confidence || 0) * 100); byId("ocr-confidence").textContent = confidence ? `Confianza OCR ${confidence}%` : "Revisión necesaria";
    byId<HTMLButtonElement>("confirm-submit").disabled = false;
    setStatus("ocr-warnings", pendingOcr!.warnings.join(" "));
    byId<HTMLFormElement>("ocr-review").hidden = false; setStatus("image-status", "Texto extraído. Revísalo antes de continuar.", "success"); byId("ocr-review").scrollIntoView({ behavior: "smooth" });
  } catch (error) { if (version !== requestVersion) return; setStatus("image-status", error instanceof Error ? error.message : "No fue posible conectar con el backend.", "error"); }
  finally { button.disabled = false; }
});

byId<HTMLFormElement>("ocr-review").addEventListener("submit", async (event) => {
  event.preventDefault(); if (!pendingOcr) return;
  const text = byId<HTMLTextAreaElement>("ocr-text").value.trim(); if (!text) { setStatus("confirm-status", "La transcripción no puede estar vacía.", "error"); return; }
  const version = ++requestVersion; byId("resultado").hidden = true;
  const button = byId<HTMLButtonElement>("confirm-submit"); button.disabled = true; setStatus("confirm-status", "Analizando la transcripción confirmada…", "loading");
  try {
    const response = await fetch(`${API_URL}/api/v1/analyze/image/confirm`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ analysis_id: pendingOcr.analysis_id, confirmed_text: text, subject: byId<HTMLInputElement>("ocr-subject").value }) });
    if (version !== requestVersion) return;
    if (!response.ok) throw new Error(await apiError(response, "No fue posible analizar la transcripción."));
    const result = await response.json();
    if (version !== requestVersion) return;
    renderResult(result); pendingOcr = null; setStatus("confirm-status", "Análisis completado.", "success");
  } catch (error) { if (version !== requestVersion) return; setStatus("confirm-status", error instanceof Error ? error.message : "No fue posible conectar con el backend.", "error"); }
  finally { button.disabled = pendingOcr === null; }
});

function safeLink(value: string) { try { const url = new URL(value); return url.protocol === "https:" ? url.href : "#"; } catch { return "#"; } }
async function loadNews(refresh = false) {
  const button = byId<HTMLButtonElement>("refresh-news"); button.disabled = true; setStatus("news-status", refresh ? "Actualizando fuentes…" : "Cargando noticias…", "loading");
  try { const response = await fetch(`${API_URL}/api/v1/cyber-news?limit=6&refresh=${refresh}`); if (!response.ok) throw new Error(); const data = await response.json(); const grid = byId("news-grid"); grid.replaceChildren(...(data.items || []).map((item: NewsItem) => { const article = document.createElement("article"); article.className = 'news-item'; const visual = document.createElement('div'); visual.className = 'news-visual'; if (item.image_url && safeLink(item.image_url) !== '#') { const img = document.createElement('img'); img.src = safeLink(item.image_url); img.alt = ''; img.loading = 'lazy'; img.addEventListener('error', () => { visual.remove(); article.classList.add('news-item-no-image'); }); visual.append(img); } else article.classList.add('news-item-no-image'); const meta = document.createElement('div'); meta.className = 'news-meta'; const source = document.createElement('span'); source.textContent = item.source; meta.append(source); if (item.published_at) { const date = document.createElement('time'); date.dateTime = item.published_at; date.textContent = new Intl.DateTimeFormat('es', { day:'numeric', month:'short', year:'numeric' }).format(new Date(item.published_at)); meta.append(date); } const title = document.createElement("h3"); title.textContent = item.title; const category = document.createElement('small'); category.textContent = item.categories?.[0] || ''; const link = document.createElement("a"); link.href = safeLink(item.url); link.target = "_blank"; link.rel = "noopener noreferrer"; link.textContent = "Leer noticia original ↗"; if (visual.childElementCount) article.append(visual); article.append(meta, title); if (category.textContent) article.append(category); article.append(link); return article; })); setStatus("news-status", `${data.items?.length || 0} noticias disponibles.`, "success"); }
  catch { setStatus("news-status", "No fue posible cargar las noticias. El analizador puede seguir utilizándose.", "error"); }
  finally { button.disabled = false; }
}
byId("refresh-news").addEventListener("click", () => loadNews(true));
loadNews();
byId("reset-analysis").addEventListener("click", () => {
  clearImage();
  byId<HTMLFormElement>("text-form").reset();
  byId("resultado").hidden = true;
  byId("analyzed-text").textContent = "";
  setStatus("text-status", "");
  activateTab("text");
  byId("message-input").focus();
});

async function loadModelStatus() {
  try {
    const response = await fetch(`${API_URL}/api/v1/model/status`);
    if (!response.ok) throw new Error();
    const status = await response.json();
    byId("model-badge").textContent = status.available ? `${status.model_id} · experimental` : "Modelo no disponible";
  } catch { byId("model-badge").textContent = "Backend no disponible"; }
}
loadModelStatus();
