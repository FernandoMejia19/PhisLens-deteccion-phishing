import { expect, test } from "@playwright/test";
import { describe, isConfirmation, isDraft, isPending, isSnapshot, type Provenance, type Value } from "../src/scripts/contracts";

const provenance: Provenance = {
  origin: "user_input", method: null,
  sources: [{ artifact_id: "texto-prueba", content_version: 1, locator: { kind: "field", path: "text" } }],
};

test("los estados sin dato conservan sus motivos y no se convierten en resultados negativos", () => {
  const fields: Value<string>[] = [
    { availability: "available", value: "Texto", provenance },
    { availability: "not_provided", reason: "cleared", provenance: null },
    { availability: "not_applicable", reason: "channel_without_subject", provenance: null },
    { availability: "not_visible", reason: "cropped", provenance },
    { availability: "extraction_failed", reason: "unreadable", provenance },
  ];
  expect(fields.map(describe)).toEqual([
    "Texto", "Sin dato: Se borró en la revisión", "No aplica: El canal no usa asunto",
    "No visible: Fuera del recorte", "Extracción incompleta: El fragmento no es legible",
  ]);
});

test("la confirmación recuperable distingue asunto borrado y asunto fuera del canal", () => {
  const request = { analysis_id: "analisis-unitario", session_id: "sesion-unitaria",
    confirmation_id: "confirmacion-unitaria", expected_content_version: 1, confirmed_text: "Texto confirmado" };
  expect(isConfirmation({ ...request, confirmed_channel: "email", subject: "" })).toBe(true);
  expect(isConfirmation({ ...request, confirmed_channel: "whatsapp" })).toBe(true);
  expect(isConfirmation({ ...request, confirmed_channel: "whatsapp", subject: "" })).toBe(false);
  expect(isConfirmation({ ...request, confirmed_channel: "email", expected_content_version: 0 })).toBe(false);
});

test("el adaptador no confunde una respuesta pendiente o heredada con un resultado canónico", () => {
  const pending = { contract: "normalized-v1", schema_version: "1.0", kind: "confirmation_pending",
    analysis_id: "analisis-unitario", retry_after_seconds: 1 };
  expect(isPending(pending)).toBe(true);
  expect(isPending({ ...pending, schema_version: "2.0" })).toBe(false);
  expect(isSnapshot(pending)).toBe(false);
  expect(isDraft({ analysis_id: "analisis-unitario", extracted_text: "Texto" })).toBe(false);
});

