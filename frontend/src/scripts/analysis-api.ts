import {
  isDraft, isLegacyDraft, isLegacyResult, isPending, isSnapshot, object,
  type Channel, type Confirmation, type LegacyLink,
} from "./contracts";

export const apiBase = (import.meta.env.PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(readonly status: number, readonly code: string, message: string) { super(message); }
}
const incompatible = () => new ApiError(0, "unexpected_contract", "El servidor no devolvió el formato solicitado. Revisa el modo de análisis.");
const json = (body: object): RequestInit => ({
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

async function request(path: string, init?: RequestInit): Promise<{ status: number; body: unknown }> {
  let response: Response;
  try {
    response = await fetch(apiBase + path, init);
  } catch {
    throw new ApiError(0, "network", "No fue posible conectar con el servidor.");
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const error = object(body) && object(body.error) ? body.error : {};
    const detail = object(body) && typeof body.detail === "string" ? body.detail : undefined;
    throw new ApiError(response.status, typeof error.code === "string" ? error.code : "",
      typeof error.message === "string" ? error.message : detail ?? "No se pudo completar la solicitud.");
  }
  return { status: response.status, body };
}

function multipart(file: File) {
  const form = new FormData();
  form.append("image", file);
  return form;
}

export const legacyApi = {
  async text(message: string, source_type: Channel, subject: string) {
    const { body } = await request("/api/v1/analyze/text", json({ message, source_type, subject }));
    if (!isLegacyResult(body)) throw incompatible();
    return body;
  },
  async image(file: File) {
    const { body } = await request("/api/v1/analyze/image", { method: "POST", body: multipart(file) });
    if (!isLegacyDraft(body)) throw incompatible();
    return body;
  },
  async confirm(analysis_id: string, confirmed_text: string, subject: string) {
    const { body } = await request("/api/v1/analyze/image/confirm", json({ analysis_id, confirmed_text, subject }));
    if (!isLegacyResult(body) || body.analysis_id !== analysis_id) throw incompatible();
    return body;
  },
};

const canonicalPath = (path: string) => `/api/v1/analyze/${path}?contract=normalized-v1`;
export const normalizedApi = {
  async text(message: string, source_type: Channel, subject?: string) {
    const { body } = await request(canonicalPath("text"), json({
      message, source_type, ...(source_type === "email" && subject !== undefined ? { subject } : {}),
    }));
    if (!isSnapshot(body) || body.input_type !== "text" || body.channel.value !== source_type) throw incompatible();
    return body;
  },
  async image(file: File) {
    const { body } = await request(canonicalPath("image"), { method: "POST", body: multipart(file) });
    if (!isDraft(body)) throw incompatible();
    return body;
  },
  async confirm(payload: Confirmation) {
    const { body, status } = await request(canonicalPath("image/confirm"), json(payload));
    if (status === 202 && isPending(body) && body.analysis_id === payload.analysis_id) return body;
    if (status === 200 && isSnapshot(body) && body.input_type === "image" &&
      body.analysis_id === payload.analysis_id && body.ocr.session_id === payload.session_id &&
      body.channel.value === payload.confirmed_channel && body.content_version === payload.expected_content_version + 1) return body;
    throw incompatible();
  },
};

export type NewsItem = {
  title: string; source: string; url: string; published_at?: string | null;
  image_url?: string | null; categories?: string[];
};
export async function news(refresh: boolean) {
  const { body } = await request(`/api/v1/cyber-news?limit=6&refresh=${refresh}`);
  return object(body) && Array.isArray(body.items) ? body.items.filter((item): item is NewsItem =>
    object(item) && typeof item.title === "string" && typeof item.source === "string" && typeof item.url === "string") : [];
}

export async function modelStatus() {
  const { body } = await request("/api/v1/model/status");
  return object(body) && body.available === true && typeof body.model_id === "string" ? body.model_id : null;
}

export async function lookupUrls(urls: string[]) {
  const { body } = await request("/api/v1/analyze/urls", json({ urls: urls.slice(0, 20), consent: true }));
  if (!object(body) || !Array.isArray(body.items)) throw incompatible();
  return body.items.filter((item): item is LegacyLink =>
    object(item) && typeof item.original_url === "string" && urls.includes(item.original_url));
}

export function describeError(error: unknown, confirmation = false): string {
  if (!(error instanceof ApiError)) return "No se pudo completar la solicitud.";
  if (confirmation && error.status === 404) return "La sesión o el plazo de recuperación venció, o el análisis ya no está disponible. Puedes conservar el texto y cargar otra captura.";
  if (error.status === 409) {
    if (error.code === "confirmation_in_progress") return "Hay otra confirmación en curso. Espera antes de volver a intentarlo.";
    if (error.code === "confirmation_payload_conflict") return "Esta confirmación ya está asociada a otro contenido. Revisa el análisis antes de enviar otra edición.";
    if (error.code === "ocr_version_conflict") return "El análisis cambió desde esta revisión. Revisa el resultado vigente o vuelve a cargar la captura.";
    return `Conflicto de análisis. ${error.message}`;
  }
  if (error.status === 422) return `Revisa los datos: ${error.message}`;
  if (error.status === 503 || error.code === "network") return `Problema temporal. ${error.message}`;
  return error.message;
}
export function retryable(error: unknown): boolean {
  return error instanceof ApiError &&
    (error.status === 503 || error.code === "network" || error.code === "confirmation_in_progress");
}

