/** JSON-safe fetch helpers. Never call response.json() on empty / HTML bodies. */

export function extractPromptLoose(text: string): string {
  const raw = (text || "").trim();
  if (!raw) return "";
  try {
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed === "string" && parsed.trim()) return parsed.trim();
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      const rec = parsed as Record<string, unknown>;
      for (const key of ["prompt", "optimized_prompt"]) {
        const val = rec[key];
        if (typeof val === "string" && val.trim()) return val.trim();
      }
    }
  } catch {
    /* truncated or wrapped JSON */
  }
  const quoted = raw.match(
    /"(?:prompt|optimized_prompt)"\s*:\s*"((?:\\.|[^"\\])*)"/s,
  );
  if (quoted?.[1]) {
    try {
      const decoded = JSON.parse(`"${quoted[1]}"`);
      if (typeof decoded === "string" && decoded.trim()) return decoded.trim();
    } catch {
      const cleaned = quoted[1].replace(/\\"/g, '"').replace(/\\n/g, "\n").trim();
      if (cleaned) return cleaned;
    }
  }
  return "";
}

/** A failed load, in one sentence, with a next step. Never include a response body. */
export function statusError(what: string, status: number): string {
  if (status === 0 || status >= 500) {
    return `${what} didn't load. The studio API isn't responding. Start it, then try again.`;
  }
  if (status === 404) {
    return `${what} isn't available from this studio.`;
  }
  return `${what} didn't load (HTTP ${status}).`;
}

/** Short human error from a FastAPI / fetch body — never dump raw JSON. */
export function errorFromBody(
  body: unknown,
  fallback = "Generate failed.",
): string {
  if (!body || typeof body !== "object") return fallback;
  const rec = body as Record<string, unknown>;
  const detail = rec.detail;
  if (typeof detail === "string" && detail.trim()) return detail.trim();
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0];
    if (typeof first === "string" && first.trim()) return first.trim();
    if (first && typeof first === "object") {
      const row = first as Record<string, unknown>;
      if (typeof row.msg === "string" && row.msg.trim()) return row.msg.trim();
    }
  }
  if (typeof rec.error === "string" && rec.error.trim()) return rec.error.trim();
  return fallback;
}

export async function readJson(res: Response): Promise<Record<string, unknown>> {
  const text = await res.text();
  if (/^<!doctype|^<html/i.test(text.trim())) {
    return {
      ok: false,
      error: statusError("The studio", res.status >= 400 ? res.status : 502),
    };
  }
  if (!text.trim()) {
    return {
      ok: false,
      error: res.statusText || `Empty response (${res.status})`,
    };
  }
  try {
    const parsed: unknown = JSON.parse(text);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return parsed as Record<string, unknown>;
    }
    if (typeof parsed === "string" && parsed.trim()) {
      return { ok: true, prompt: parsed.trim() };
    }
    return { ok: true, data: parsed };
  } catch {
    const prompt = extractPromptLoose(text);
    if (prompt) return { ok: true, prompt };
    const snippet = text.replace(/\s+/g, " ").trim().slice(0, 160);
    return {
      ok: false,
      error: snippet
        ? `Reply was not valid JSON. ${snippet}`
        : res.statusText || `Invalid JSON (${res.status})`,
    };
  }
}
