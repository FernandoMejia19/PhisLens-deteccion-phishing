import { isConfirmation, object, type Confirmation } from "./contracts";
import { apiBase } from "./analysis-api";

const key = `phislens-ocr-recovery:${apiBase}`;
const sessionMs = 30 * 60_000;
const replayMs = 10 * 60_000;
export type Recovery = {
  payload: Confirmation;
  sessionUntil: number;
  replayUntil?: number;
};

export function newRecovery(payload: Confirmation, createdAt: string): Recovery {
  return { payload, sessionUntil: Date.parse(createdAt) + sessionMs };
}

export function markPublished(record: Recovery, confirmedAt: string): Recovery {
  return { ...record, replayUntil: Math.min(record.sessionUntil, Date.parse(confirmedAt) + replayMs) };
}

export function expired(record: Recovery): boolean {
  return Date.now() >= (record.replayUntil ?? record.sessionUntil);
}

export function writeRecovery(record: Recovery | null): boolean {
  try {
    if (record && !expired(record)) sessionStorage.setItem(key, JSON.stringify(record));
    else sessionStorage.removeItem(key);
    return true;
  } catch { return false; }
}

export function readRecovery(): Recovery | null {
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return null;
    const data: unknown = JSON.parse(raw);
    if (object(data) && isConfirmation(data.payload) && typeof data.sessionUntil === "number" &&
      Number.isFinite(data.sessionUntil) && (data.replayUntil === undefined ||
        (typeof data.replayUntil === "number" && Number.isFinite(data.replayUntil) && data.replayUntil <= data.sessionUntil))) {
      const record: Recovery = { payload: data.payload, sessionUntil: data.sessionUntil, replayUntil: data.replayUntil };
      if (!expired(record)) return record;
    }
  } catch { /* Ignore invalid or unavailable tab storage. */ }
  writeRecovery(null);
  return null;
}

