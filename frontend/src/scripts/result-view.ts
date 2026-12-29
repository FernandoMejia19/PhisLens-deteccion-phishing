import { describe, channels, origins, type LegacyLink, type LegacyResult, type LegacyStructure,
  type Provenance, type Snapshot } from "./contracts";
import { lookupUrls } from "./analysis-api";
import { renderSender } from "./sender-view";

export const byId = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
export function setStatus(id: string, message: string, kind = "") {
  const el = byId(id);
  el.textContent = message;
  el.dataset.kind = kind;
}

function listValue(value: unknown): string[] {
  return Array.isArray(value) ? value.filter(item => item != null && String(item).trim()).map(String)
    : value == null ? [] : [String(value)];
}
function paragraph(text: string) {
  const p = document.createElement("p");
  p.textContent = text;
  return p;
}
function card(title: string, ...children: Node[]) {
  const element = document.createElement("article");
  const heading = document.createElement("strong");
  element.className = "structured-card";
  heading.textContent = title;
  element.append(heading, ...children);
  return element;
}
function addCards(containerId: string, fields: [string, unknown][]) {
  const items = fields.flatMap(([title, value]) => {
    const values = listValue(value);
    return values.length ? [card(title, ...values.map(paragraph))] : [];
  });
  byId(containerId).replaceChildren(...(items.length ? items : [paragraph("No identificado en la imagen.")]));
}

export function renderLegacyStructure(data: LegacyStructure, result = false) {
  const general = data.general_information ?? {};
  const identified = data.identified_data ?? {};
  const message = data.message ?? {};
  byId(result ? "structured-result" : "structured-ocr").hidden = false;
  if (result) {
    addCards("result-structured-content", [
      ["Tipo de contenido", data.content_type], ["Remitente", general.sender_name],
      ["Correo", general.sender_email], ["Asunto", general.subject],
      ["Datos identificados", listValue(identified.email_addresses)
        .concat(listValue(identified.phone_numbers), listValue(identified.verification_codes))],
      ["Enlaces", data.links?.map(item => item.original_url)], ["Acciones", message.requested_actions],
    ]);
    return;
  }
  byId("structured-summary").replaceChildren(
    paragraph(`Tipo detectado: ${data.content_type || "No identificado"}`),
    paragraph(data.extraction_status === "completed" ? "Extracción completada" : "Extracción parcial"),
  );
  addCards("structured-general", [["Remitente", general.sender_name], ["Correo del remitente", general.sender_email],
    ["Destinatario", general.recipient], ["Asunto", general.subject], ["Fecha", general.date], ["Hora", general.time]]);
  addCards("structured-data", [["Personas", identified.people], ["Instituciones", identified.institutions],
    ["Teléfonos", identified.phone_numbers], ["Correos", identified.email_addresses], ["Identificaciones", identified.identification_numbers],
    ["Montos", identified.monetary_amounts], ["Códigos", identified.verification_codes],
    ["Referencias", identified.reference_numbers], ["Otros datos", identified.other]]);
  addCards("structured-message", [["Saludo", message.greeting], ["Cuerpo", message.body], ["Acciones solicitadas", message.requested_actions],
    ["Advertencias", message.warnings], ["Despedida", message.closing], ["Firma", message.signature]]);
  addCards("structured-links", [["Enlaces detectados", data.links?.map(item => `${item.original_url} · dominio: ${item.domain}`)],
    ["Adjuntos", data.attachments?.map(item => item.filename || item.name || item)]]);
}

function provenanceText(source: Provenance, current: number) {
  const references = source.sources.map(ref => {
    const version = ref.content_version === current ? "versión actual" : `versión anterior ${ref.content_version}`;
    const location = ref.locator.kind === "text" ? `caracteres ${ref.locator.start + 1}–${ref.locator.end}`
      : ref.locator.kind === "ocr_region" ? "región de la captura" : "campo de origen";
    return `${location} de la ${version}`;
  });
  return `${origins[source.origin]} · ${references.join("; ")}`;
}

const reputation: Record<string, string> = {
  malicious: "Amenaza reportada por Google (posible sitio peligroso)",
  no_threat_found: "Sin detecciones conocidas; no demuestra seguridad",
  not_queried: "No consultada", unavailable: "Proveedor no disponible", error: "Error de consulta",
};
function urlPanel(links: LegacyLink[], current: () => boolean, status = "No se detectaron URLs.", canonical?: Snapshot) {
  const results = document.createElement("div");
  const panel = card("Análisis de URLs", results);
  const originals = links.map(item => item.original_url);
  const observations = canonical?.urls.availability === "available" ? canonical.urls.value : [];
  function draw(items: LegacyLink[]) {
    results.replaceChildren();
    for (const link of links) {
      const checked = items.find(item => item.original_url === link.original_url) ?? link;
      const observation = observations.find(item => item.original === link.original_url);
      const label = checked.reputation ? reputation[checked.reputation] ?? checked.reputation : reputation.not_queried;
      results.append(paragraph(link.original_url));
      if (observation && canonical) {
        results.append(paragraph(`Normalización: ${describe(observation.normalized)}. ${label}`),
          paragraph(provenanceText(observation.provenance, canonical.content_version)));
      } else {
        results.append(paragraph(`Dominio: ${checked.domain || "no identificado"} · Protocolo: ${checked.protocol || "no identificado"} · Ruta: ${checked.path || "/"} · ${label}`),
          paragraph(`Características: ${(checked.suspicious_features || []).join(", ") || "ninguna identificada"}`));
      }
      if (checked.source || checked.checked_at) results.append(paragraph(`Fuente: ${checked.source ?? ""} · ${checked.checked_at ?? ""}`));
      if (checked.limitations?.length) results.append(paragraph(checked.limitations.join(" ")));
    }
    if (!links.length) results.append(paragraph(status));
  }
  draw([]);
  if (links.length) {
    const notice = paragraph("Consultar comparte hasta 20 URLs completas con Google. Pueden contener datos privados. El proveedor puede omitir amenazas o reportar sitios por error.");
    const advisory = document.createElement("a");
    advisory.href = "https://safebrowsing.google.com/";
    advisory.textContent = "Información de Google Safe Browsing";
    advisory.target = "_blank";
    advisory.rel = "noopener noreferrer";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "button button-secondary";
    button.textContent = "Autorizar consulta de estas URLs";
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        const items = await lookupUrls(originals);
        if (current()) draw(items);
      } catch {
        if (current()) notice.textContent = "No fue posible consultar reputación. El resultado del análisis sigue disponible.";
      } finally { button.disabled = false; }
    });
    panel.append(notice, advisory, button);
  }
  return panel;
}

function renderCanonicalLayers(snapshot: Snapshot, current: () => boolean) {
  const version = snapshot.content_version;
  const identity = (["display_name", "email", "phone", "domain"] as const).map((key, index) => {
    const field = snapshot.identity[key];
    const label = ["Nombre mostrado", "Correo", "Teléfono", "Dominio"][index];
    return paragraph(`${label}: ${describe(field)}${field.provenance ? ` · ${provenanceText(field.provenance, version)}` : ""}`);
  });
  const sender = card("Remitente", ...identity, paragraph("Estos datos describen lo encontrado en el mensaje. No acreditan la identidad del remitente."));
  sender.id = "sender-analysis";
  const content = card("Contenido confirmado",
    paragraph(`Canal: ${channels[snapshot.channel.value]} · ${provenanceText(snapshot.channel.provenance, version)}`),
    ...([["Asunto", snapshot.content.subject], ["Idioma", snapshot.content.language]] as const)
      .map(([label, field]) => paragraph(`${label}: ${describe(field)}${field.provenance ? ` · ${provenanceText(field.provenance, version)}` : ""}`)),
    paragraph(`Versión ${version} · ${provenanceText(snapshot.content.body.provenance, version)}`));
  const urls = snapshot.urls.availability === "available" ? snapshot.urls.value : [];
  const notes: Node[] = [];
  if (snapshot.evidence.availability === "available") {
    for (const evidence of snapshot.evidence.value) {
      const text = evidence.kind === "url"
        ? urls.find(item => item.id === evidence.target)?.original ?? "URL"
        : `Dato citado en el mensaje: ${evidence.value}`;
      notes.push(paragraph(`${text} · ${provenanceText(evidence.provenance, version)}`));
    }
  } else notes.push(paragraph(describe(snapshot.evidence)));
  const urlStatus = snapshot.urls.availability === "available" ? undefined : describe(snapshot.urls);
  byId("multilayer-content").replaceChildren(sender, content,
    urlPanel(urls.map(item => ({ original_url: item.original })), current, urlStatus, snapshot),
    card("Evidencias y procedencia", ...(notes.length ? notes : [paragraph("No se registraron evidencias adicionales.")])));
  byId("multilayer-result").hidden = false;
  byId("structured-result").hidden = true;
  byId("result-original-panel").hidden = snapshot.input_type !== "image";
  byId("result-original").textContent = snapshot.input_type === "image" ? snapshot.content.original_text.value : "";
}

export function renderResult(result: LegacyResult | Snapshot, current: () => boolean) {
  const canonical = "contract" in result;
  const summary = canonical ? result.results : result;
  const phishing = summary.prediction.label === "possible_phishing";
  const percent = summary.prediction.phishing_score * 100;
  const legitimate = summary.prediction.legitimate_score * 100;
  byId("result-banner").dataset.result = phishing ? "danger" : "clear";
  byId("result-title").textContent = phishing ? "Posible phishing" : `Sin indicios de phishing según ${summary.model.model_id}`;
  byId("model-badge").textContent = `${summary.model.model_id} · experimental`;
  byId("model-details").textContent = `Modelo ${summary.model.model_id} · versión ${summary.model.version}` +
    (canonical ? "" : ` · ${result.processing_ms.toFixed(0)} ms`);
  byId("result-warnings").textContent = summary.warnings.join(" ");
  if (canonical) {
    renderCanonicalLayers(result, current);
  } else {
    byId("result-original-panel").hidden = true;
    const layers = result.multilayer;
    byId("multilayer-result").hidden = !layers;
    if (layers) {
      addCards("multilayer-content", [["Asunto", layers.content?.subject], [`Texto enviado a ${summary.model.model_id}`, layers.content?.text],
        [`${summary.model.model_id} · análisis del contenido`, `${summary.prediction.label} · puntuación ${summary.prediction.phishing_score}`]]);
      byId("multilayer-content").prepend(renderSender(layers.sender ?? {}));
      byId("multilayer-content").append(urlPanel(layers.urls?.items ?? [], current));
    }
    if (result.structured_extraction) renderLegacyStructure(result.structured_extraction, true);
    else byId("structured-result").hidden = true;
  }
  byId("result-explanation").textContent = summary.explanation;
  byId("phishing-score").textContent = `${percent.toFixed(1)}%`;
  byId("phishing-value").textContent = `${percent.toFixed(1)}%`;
  byId("legitimate-value").textContent = `${legitimate.toFixed(1)}%`;
  byId<HTMLProgressElement>("phishing-progress").value = percent;
  byId<HTMLProgressElement>("legitimate-progress").value = legitimate;
  byId("score-notice").textContent = summary.prediction.score_notice;
  byId("experimental-notice").textContent = canonical ? "" : result.experimental_notice;
  byId("analyzed-text").textContent = canonical ? result.content.body.value : result.original_text;
  const indicators = summary.indicators.map(item => {
    const el = card(item.title, paragraph(item.detail), paragraph(`Coincidencias: ${item.evidence.join(", ")}`));
    el.className = "indicator";
    return el;
  });
  byId("indicator-list").replaceChildren(...(indicators.length ? indicators
    : [paragraph("No se detectaron indicadores concretos de la lista evaluada.")]));
  byId("recommendation-list").replaceChildren(...summary.recommendations.map(value => {
    const li = document.createElement("li");
    li.textContent = value;
    return li;
  }));
  const section = byId("resultado");
  section.hidden = false;
  section.scrollIntoView({ behavior: "smooth", block: "start" });
}

