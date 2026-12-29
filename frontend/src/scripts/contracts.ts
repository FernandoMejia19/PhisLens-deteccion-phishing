export type Channel = "general" | "email" | "sms" | "whatsapp";
export type Mode = "v1" | "normalized-v1";
export const channels: Record<Channel, string> = {
  general: "Texto general", email: "Correo electrónico", sms: "SMS", whatsapp: "WhatsApp",
};

const reasons = {
  not_provided: {
    omitted: "No se indicó", cleared: "Se borró en la revisión", not_confirmed: "Pendiente de confirmar",
    not_detected: "No se encontró", ambiguous_attribution: "No se pudo atribuir a un único remitente",
    not_attempted: "La comprobación no se realizó",
  },
  not_applicable: {
    channel_without_subject: "El canal no usa asunto", input_without_ocr: "La entrada no usa OCR",
    channel_without_sender_field: "El campo no corresponde a este canal",
  },
  not_visible: { cropped: "Fuera del recorte", not_in_capture: "No se ve en la captura" },
  extraction_failed: {
    unreadable: "El fragmento no es legible", ocr_failed: "Falló el OCR",
    parser_failed: "No se pudo extraer", ambiguous_normalization: "No se pudo normalizar con certeza",
  },
} as const;

export const origins = {
  user_input: "Texto o dato ingresado", ocr_original: "OCR original",
  ocr_confirmed: "Revisión confirmada", parser_extraction: "Extracción automática",
  external_provider: "Proveedor externo",
} as const;

type Artifact = { artifact_id: string; content_version: number };
type Locator =
  | { kind: "field"; path: "text" | "subject" | "channel" | "regions" | "confidence" }
  | { kind: "text"; path: "text" | "subject"; start: number; end: number }
  | { kind: "ocr_region"; region_id: string };
export type Provenance = {
  origin: keyof typeof origins;
  sources: (Artifact & { locator: Locator })[];
  method: string | null;
};
type Unavailable = {
  [K in keyof typeof reasons]: {
    availability: K;
    reason: keyof (typeof reasons)[K];
  } & (K extends "not_visible" | "extraction_failed"
    ? { provenance: Provenance } : { provenance: Provenance | null });
}[keyof typeof reasons];
export type Available<T> = { availability: "available"; value: T; provenance: Provenance };
export type Value<T> = Available<T> | Unavailable;

export function describe<T>(field: Value<T>): string {
  if (field.availability === "available") return String(field.value);
  const labels: Record<string, string> = reasons[field.availability];
  const label = { not_provided: "Sin dato", not_applicable: "No aplica",
    not_visible: "No visible", extraction_failed: "Extracción incompleta" }[field.availability];
  return `${label}: ${labels[field.reason]}`;
}

type Region = {
  id: string; text: string; confidence: number;
  x_min: number; x_max: number; y_min: number; y_max: number;
};
type OcrCapture = {
  session_id: string; attempt_id: string; attempt: number; draft_version: number; state: "active";
  detected_channel: Value<Channel>; suggested_subject: Value<string>; confidence: Value<number>;
  regions: Value<Region[]>; width: number; height: number; warnings: string[];
};
type Canonical = { contract: "normalized-v1"; schema_version: "1.0"; analysis_id: string };
type Envelope = Canonical & { created_at: string; content_version: number; original: Artifact };
export type Draft = Envelope & {
  kind: "draft"; input_type: "image"; ocr: OcrCapture;
  content: { original_text: Available<string>; confirmed_text: Extract<Unavailable, { availability: "not_provided" }> };
};
type Content = {
  subject: Value<string>; body: Available<string>; original_text: Available<string>;
  confirmed_text: Value<string>; language: Value<string>;
};
export type Observation = {
  id: string; content_version: number; provenance: Provenance;
};
export type DetectedUrl = Observation & {
  original: string; normalized: Value<string>; extraction: "extracted" | "ambiguous";
};
type Evidence = Observation & ({ kind: "url"; target: string }
  | { kind: "sender_candidate"; field: "email" | "display_name"; value: string });
export type Indicator = { code: string; title: string; detail: string; evidence: string[] };
export type Prediction = {
  label: "possible_phishing" | "no_phishing_indications"; predicted_class: 0 | 1;
  phishing_score: number; legitimate_score: number; threshold: number; score_notice: string;
};
type Results = {
  prediction: Prediction; model: { model_id: string; version: string; [key: string]: unknown };
  indicators: Indicator[]; explanation: string; recommendations: string[]; warnings: string[];
};
type ReviewSnapshot = Envelope & {
  kind: "snapshot"; channel: Available<Channel>; content: Content;
  identity: { email: Value<string>; display_name: Value<string>; phone: Value<string>; domain: Value<string> };
  urls: Value<DetectedUrl[]>; evidence: Value<Evidence[]>; results: Results;
};
export type Snapshot = ReviewSnapshot & (
  { input_type: "text" } | { input_type: "image"; ocr: OcrCapture & { confirmed_version: number; confirmed_at: string } }
);
export type Pending = Canonical & { kind: "confirmation_pending"; retry_after_seconds: number };
export type Confirmation = {
  analysis_id: string; session_id: string; confirmation_id: string; expected_content_version: number;
  confirmed_channel: Channel; confirmed_text: string; subject?: string;
};

export type LegacyLink = {
  original_url: string; domain?: string | null; protocol?: string | null; path?: string | null;
  reputation?: string; suspicious_features?: string[]; source?: string | null;
  checked_at?: string; limitations?: string[];
};
export type Phone = {
  original_number?: string | null; prefix?: string; country_name?: string | null; country?: string | null;
  normalized_number?: string; possible?: boolean | null; valid?: boolean | null; line_type?: string;
};
export type LegacySender = Phone & {
  kind?: string; email?: string | null; domain?: string | null; format_valid?: boolean;
  assessment?: string; suspicious_signals?: string[]; warnings?: string[]; candidates?: Phone[];
  technical_checks?: { status?: string; checks?: Record<string, { status: string; finding?: string; records?: string[] }> };
};
export type LegacyStructure = {
  general_information?: Record<string, unknown>; identified_data?: Record<string, unknown>;
  message?: Record<string, unknown>; content_type?: string; extraction_status?: string;
  links?: LegacyLink[]; attachments?: { filename?: string; name?: string }[];
};
export type LegacyResult = Results & {
  analysis_id: string; processing_ms: number; original_text: string; experimental_notice: string;
  structured_extraction?: LegacyStructure;
  multilayer?: { sender?: LegacySender; content?: { subject?: string; text?: string }; urls?: { items?: LegacyLink[] } };
};
export type LegacyDraft = {
  analysis_id: string; extracted_text: string; suggested_subject: string;
  structured_data: LegacyStructure; ocr: { mean_confidence?: number }; warnings: string[];
};

export const object = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null && !Array.isArray(x);
const string = (x: unknown): x is string => typeof x === "string";
const positive = (x: unknown): x is number => Number.isSafeInteger(x) && Number(x) > 0;
const finite = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
const score = (x: unknown): x is number => finite(x) && x >= 0 && x <= 1;
const date = (x: unknown): x is string => string(x) && Number.isFinite(Date.parse(x));
const strings = (x: unknown): x is string[] => Array.isArray(x) && x.every(string);
export const isChannel = (x: unknown): x is Channel => string(x) && Object.hasOwn(channels, x);
const artifact = (x: unknown): x is Artifact => object(x) && string(x.artifact_id) && positive(x.content_version);
function locator(x: unknown): x is Locator {
  if (!object(x)) return false;
  if (x.kind === "field") return ["text", "subject", "channel", "regions", "confidence"].includes(String(x.path));
  if (x.kind === "ocr_region") return string(x.region_id);
  return x.kind === "text" && (x.path === "text" || x.path === "subject") &&
    (x.start === 0 || positive(x.start)) && positive(x.end) && x.start < x.end;
}
function provenance(x: unknown): x is Provenance {
  return object(x) && string(x.origin) && Object.hasOwn(origins, x.origin) && (x.method === null || string(x.method)) &&
    Array.isArray(x.sources) && x.sources.length > 0 &&
    x.sources.every(source => object(source) && locator(source.locator) && artifact(source));
}
function available<T>(x: unknown, check: (v: unknown) => v is T): x is Available<T> {
  return object(x) && x.availability === "available" && check(x.value) && provenance(x.provenance);
}
function field<T>(x: unknown, check: (v: unknown) => v is T): x is Value<T> {
  if (available(x, check)) return true;
  if (!object(x) || !string(x.availability) || !Object.hasOwn(reasons, x.availability) || !string(x.reason) || "value" in x) return false;
  return Object.hasOwn(reasons[x.availability as keyof typeof reasons], x.reason) &&
    (provenance(x.provenance) || (x.provenance === null && (x.availability === "not_provided" || x.availability === "not_applicable")));
}
const canonical = (x: Record<string, unknown>) => x.contract === "normalized-v1" && x.schema_version === "1.0" && string(x.analysis_id);
const envelope = (x: Record<string, unknown>) => canonical(x) && date(x.created_at) && positive(x.content_version) && artifact(x.original);
const region = (x: unknown): x is Region => object(x) && string(x.id) && string(x.text) && score(x.confidence) &&
  [x.x_min, x.x_max, x.y_min, x.y_max].every(finite);
function capture(x: unknown): x is OcrCapture {
  return object(x) && string(x.session_id) && string(x.attempt_id) && positive(x.attempt) && positive(x.draft_version)
    && x.state === "active" && field(x.detected_channel, isChannel) && field(x.suggested_subject, string)
    && field(x.confidence, score) && field(x.regions, (v): v is Region[] => Array.isArray(v) && v.every(region))
    && positive(x.width) && positive(x.height) && strings(x.warnings);
}
const observation = (x: Record<string, unknown>) => string(x.id) && positive(x.content_version) && provenance(x.provenance);
const url = (x: unknown): x is DetectedUrl => object(x) && observation(x) && string(x.original) &&
  field(x.normalized, string) && (x.extraction === "extracted" || x.extraction === "ambiguous");
const evidence = (x: unknown): x is Evidence => object(x) && observation(x) &&
  ((x.kind === "url" && string(x.target)) ||
   (x.kind === "sender_candidate" && (x.field === "email" || x.field === "display_name") && string(x.value)));
function result(x: unknown): x is Results {
  if (!object(x) || !object(x.prediction) || !object(x.model)) return false;
  const p = x.prediction;
  return string(x.model.model_id) && string(x.model.version) &&
    (p.label === "possible_phishing" || p.label === "no_phishing_indications") &&
    (p.predicted_class === 0 || p.predicted_class === 1) && score(p.phishing_score) &&
    score(p.legitimate_score) && score(p.threshold) && string(p.score_notice) &&
    string(x.explanation) && strings(x.recommendations) && strings(x.warnings) &&
    Array.isArray(x.indicators) && x.indicators.every(i => object(i) && string(i.code) && string(i.title) && string(i.detail) && strings(i.evidence));
}
export function isDraft(x: unknown): x is Draft {
  return object(x) && envelope(x) && x.kind === "draft" && x.input_type === "image" && capture(x.ocr) &&
    x.ocr.draft_version === x.content_version && object(x.content) && available(x.content.original_text, string) &&
    field(x.content.confirmed_text, string) && x.content.confirmed_text.availability === "not_provided" &&
    x.content.confirmed_text.reason === "not_confirmed";
}
export function isSnapshot(x: unknown): x is Snapshot {
  if (!object(x) || !envelope(x) || x.kind !== "snapshot" || !available(x.channel, isChannel) ||
      !object(x.content) || !object(x.identity) || !result(x.results)) return false;
  const c = x.content;
  const i = x.identity;
  if (!field(c.subject, string) || !available(c.body, string) || !available(c.original_text, string) ||
      !field(c.confirmed_text, string) || !field(c.language, string) ||
      !field(i.email, string) || !field(i.display_name, string) || !field(i.phone, string) || !field(i.domain, string) ||
      !field(x.urls, (v): v is DetectedUrl[] => Array.isArray(v) && v.every(url)) ||
      !field(x.evidence, (v): v is Evidence[] => Array.isArray(v) && v.every(evidence))) return false;
  if (x.channel.value !== "email" && c.subject.availability !== "not_applicable") return false;
  if (x.input_type === "text") return c.confirmed_text.availability === "not_applicable";
  const ocr = x.ocr;
  return x.input_type === "image" && c.confirmed_text.availability === "available" && object(ocr) &&
    ocr.confirmed_version === x.content_version && date(ocr.confirmed_at) && capture(ocr);
}
export const isPending = (x: unknown): x is Pending =>
  object(x) && canonical(x) && x.kind === "confirmation_pending" && positive(x.retry_after_seconds);
export const isConfirmation = (x: unknown): x is Confirmation =>
  object(x) && string(x.analysis_id) && string(x.session_id) && string(x.confirmation_id) &&
  positive(x.expected_content_version) && isChannel(x.confirmed_channel) && string(x.confirmed_text) &&
  (x.confirmed_channel === "email" ? x.subject === undefined || string(x.subject) : x.subject === undefined);
export const isLegacyResult = (x: unknown): x is LegacyResult =>
  object(x) && !("contract" in x) && string(x.analysis_id) && string(x.original_text) &&
  finite(x.processing_ms) && string(x.experimental_notice) && result(x);
export const isLegacyDraft = (x: unknown): x is LegacyDraft =>
  object(x) && !("contract" in x) && string(x.analysis_id) && string(x.extracted_text) &&
  string(x.suggested_subject) && object(x.structured_data) && object(x.ocr) && strings(x.warnings);

