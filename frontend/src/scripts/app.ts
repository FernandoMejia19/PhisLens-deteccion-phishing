const API_URL = (import.meta.env.PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
const MAX_FILE_SIZE = 10 * 1024 * 1024;
const VALID_TYPES = new Set(["image/png", "image/jpeg", "image/webp"]);

type PhoneDetails = {
  raw?: string | null;
  e164?: string | null;
  country_code?: string | null;
  country?: string | null;
  location?: string | null;
  carrier?: string | null;
};

type Analysis = {
  document_type: "text" | "email" | "whatsapp";
  subtype: string;
  classification_confidence: number;
  raw_text: string;
  ocr: { region_count: number; mean_confidence: number };
  entities: { emails: string[]; phones: string[]; urls: string[] };
  email?: {
    subject?: string | null;
    sender?: { display_name?: string | null; email?: string | null; inferred?: boolean };
    recipients?: string[];
    sent_at_visible?: string | null;
    body?: string | null;
  };
  whatsapp?: {
    chat_name?: string | null;
    phone_details?: PhoneDetails | null;
    messages?: Array<{ text: string; time?: string | null; direction: string }>;
    chats?: Array<{
      phone_details?: PhoneDetails | null;
      message_preview?: string | null;
      time?: string | null;
    }>;
  };
  warnings?: string[];
};

type NewsItem = {
  id: string;
  title: string;
  summary: string;
  url: string;
  published_at?: string | null;
  source: string;
  categories: string[];
};

const get = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const form = get<HTMLFormElement>("upload-form");
const fileInput = get<HTMLInputElement>("image-input");
const dropZone = get<HTMLLabelElement>("drop-zone");
const preview = get<HTMLDivElement>("file-preview");
const previewImage = get<HTMLImageElement>("preview-image");
const analyzeButton = get<HTMLButtonElement>("analyze-button");
const formStatus = get<HTMLParagraphElement>("form-status");
let selectedFile: File | null = null;
let previewUrl: string | null = null;

function setStatus(message: string, kind: "error" | "success" | "loading" | "" = "") {
  formStatus.textContent = message;
  formStatus.dataset.kind = kind;
}

function clearFile() {
  selectedFile = null;
  fileInput.value = "";
  analyzeButton.disabled = true;
  preview.hidden = true;
  dropZone.hidden = false;
  setStatus("");
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
}

function selectFile(file: File) {
  if (!VALID_TYPES.has(file.type)) {
    clearFile();
    setStatus("Formato no compatible. Elige una imagen PNG, JPG o WEBP.", "error");
    return;
  }
  if (file.size > MAX_FILE_SIZE) {
    clearFile();
    setStatus("La imagen supera el límite de 10 MB.", "error");
    return;
  }
  selectedFile = file;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = URL.createObjectURL(file);
  previewImage.src = previewUrl;
  get("file-name").textContent = file.name;
  get("file-size").textContent = `${(file.size / 1024 / 1024).toFixed(2)} MB`;
  preview.hidden = false;
  dropZone.hidden = true;
  analyzeButton.disabled = false;
  setStatus("Imagen lista para analizar.", "success");
}

fileInput.addEventListener("change", () => {
  const file = fileInput.files?.[0];
  if (file) selectFile(file);
});

get<HTMLButtonElement>("remove-file").addEventListener("click", clearFile);

for (const eventName of ["dragenter", "dragover"]) {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add("is-dragging");
  });
}
for (const eventName of ["dragleave", "drop"]) {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.remove("is-dragging");
  });
}
dropZone.addEventListener("drop", (event) => {
  const file = event.dataTransfer?.files[0];
  if (file) selectFile(file);
});

function safeText(value: unknown, fallback = "No visible") {
  return typeof value === "string" && value.trim() ? value : fallback;
}

function field(label: string, value: unknown) {
  const wrapper = document.createElement("div");
  wrapper.className = "data-field";
  const name = document.createElement("span");
  name.textContent = label;
  const content = document.createElement("strong");
  content.textContent = safeText(value);
  wrapper.append(name, content);
  return wrapper;
}

function phoneBlock(details: PhoneDetails | null | undefined, message?: string | null, time?: string | null) {
  const card = document.createElement("div");
  card.className = "phone-card";
  card.append(
    field("Número", details?.e164 || details?.raw),
    field("Origen estimado", details?.location || details?.country),
    field("País", details?.country ? `${details.country}${details.country_code ? ` · ${details.country_code}` : ""}` : null),
  );
  if (details?.carrier) card.append(field("Operadora", details.carrier));
  if (message) card.append(field(time ? `Mensaje · ${time}` : "Mensaje", message));
  return card;
}

function renderAnalysis(analysis: Analysis) {
  const results = get<HTMLElement>("resultado");
  const content = get<HTMLDivElement>("structured-content");
  content.replaceChildren();
  const labels = { text: "TEXTO", email: "CORREO", whatsapp: "WHATSAPP" };
  get("result-type").textContent = labels[analysis.document_type] || "CAPTURA";

  const confidence = Math.round((analysis.ocr?.mean_confidence || 0) * 100);
  get("confidence-value").textContent = `${confidence}%`;
  get("confidence-ring").style.setProperty("--confidence", `${confidence * 3.6}deg`);
  get("region-count").textContent = String(analysis.ocr?.region_count || 0);
  get("email-count").textContent = String(analysis.entities?.emails?.length || 0);
  get("phone-count").textContent = String(analysis.entities?.phones?.length || 0);
  get("url-count").textContent = String(analysis.entities?.urls?.length || 0);
  get("raw-text").textContent = analysis.raw_text || "No se detectó texto legible.";

  if (analysis.document_type === "email" && analysis.email) {
    const sender = [analysis.email.sender?.display_name, analysis.email.sender?.email].filter(Boolean).join(" · ");
    content.append(
      field("Asunto", analysis.email.subject),
      field("Remitente", sender),
      field("Destinatarios", analysis.email.recipients?.join(", ")),
      field("Fecha visible", analysis.email.sent_at_visible),
      field("Mensaje", analysis.email.body),
    );
  } else if (analysis.document_type === "whatsapp" && analysis.whatsapp) {
    if (analysis.subtype === "chat_list") {
      const chats = analysis.whatsapp.chats || [];
      chats.forEach((chat) => content.append(phoneBlock(chat.phone_details, chat.message_preview, chat.time)));
      if (!chats.length) content.append(field("Resultado", "No se detectaron conversaciones completas."));
    } else {
      content.append(field("Contacto", analysis.whatsapp.chat_name));
      content.append(phoneBlock(analysis.whatsapp.phone_details));
      const messages = analysis.whatsapp.messages || [];
      const conversation = document.createElement("div");
      conversation.className = "conversation";
      messages.forEach((message) => {
        const bubble = document.createElement("div");
        bubble.className = `message ${message.direction === "outgoing" ? "outgoing" : "incoming"}`;
        bubble.textContent = message.text;
        if (message.time) {
          const time = document.createElement("span");
          time.textContent = message.time;
          bubble.append(time);
        }
        conversation.append(bubble);
      });
      content.append(conversation);
    }
  } else {
    content.append(field("Transcripción", analysis.raw_text,));
  }

  if (analysis.warnings?.length) {
    const warning = document.createElement("div");
    warning.className = "warning";
    warning.textContent = analysis.warnings.join(" ");
    content.append(warning);
  }
  results.hidden = false;
  results.scrollIntoView({ behavior: "smooth", block: "start" });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!selectedFile) return;
  analyzeButton.disabled = true;
  analyzeButton.classList.add("is-loading");
  setStatus("Leyendo y organizando la captura…", "loading");
  const body = new FormData();
  body.append("image", selectedFile);
  try {
    const response = await fetch(`${API_URL}/api/v1/analyze-image`, { method: "POST", body });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(payload.detail || "No fue posible analizar la imagen.");
    renderAnalysis(payload.analysis as Analysis);
    setStatus("Análisis completado.", "success");
  } catch (error) {
    const message = error instanceof Error ? error.message : "No fue posible conectar con el backend.";
    setStatus(message, "error");
  } finally {
    analyzeButton.disabled = false;
    analyzeButton.classList.remove("is-loading");
  }
});

function formatDate(value?: string | null) {
  if (!value) return "Fecha no disponible";
  return new Intl.DateTimeFormat("es-EC", { day: "2-digit", month: "short", year: "numeric" }).format(new Date(value));
}

function safeUrl(value: string) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" ? url.href : "#";
  } catch {
    return "#";
  }
}

function newsCard(item: NewsItem, index: number) {
  const article = document.createElement("article");
  article.className = "news-card";
  const meta = document.createElement("div");
  meta.className = "news-meta";
  meta.innerHTML = `<span>${String(index + 1).padStart(2, "0")}</span><span></span>`;
  const source = document.createElement("strong");
  source.textContent = item.source;
  meta.append(source);
  const title = document.createElement("h3");
  title.textContent = item.title;
  const summary = document.createElement("p");
  summary.textContent = item.summary;
  const footer = document.createElement("div");
  footer.className = "news-card-footer";
  const date = document.createElement("span");
  date.textContent = formatDate(item.published_at);
  const link = document.createElement("a");
  link.href = safeUrl(item.url);
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = "Leer fuente";
  footer.append(date, link);
  article.append(meta, title, summary, footer);
  return article;
}

async function loadNews(refresh = false) {
  const grid = get<HTMLDivElement>("news-grid");
  const status = get<HTMLParagraphElement>("news-status");
  const button = get<HTMLButtonElement>("refresh-news");
  status.hidden = false;
  status.textContent = refresh ? "Actualizando fuentes…" : "Cargando noticias…";
  button.disabled = true;
  try {
    const response = await fetch(`${API_URL}/api/v1/cyber-news?limit=6&refresh=${refresh}`);
    if (!response.ok) throw new Error();
    const payload = await response.json();
    const items = (payload.items || []) as NewsItem[];
    grid.replaceChildren(...items.map(newsCard));
    status.textContent = items.length
      ? `${items.length} noticias · ${payload.stale ? "caché de respaldo" : "fuentes verificadas"}`
      : "No hay noticias disponibles por el momento.";
  } catch {
    status.textContent = "No fue posible cargar las noticias. Comprueba que el backend esté activo.";
  } finally {
    button.disabled = false;
  }
}

get<HTMLButtonElement>("refresh-news").addEventListener("click", () => loadNews(true));
loadNews();

