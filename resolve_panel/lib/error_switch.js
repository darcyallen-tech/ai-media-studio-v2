"use strict";

(function (root) {
const POLICY_MARKERS = [
  "content_policy_violation",
  "content_policy",
  "content policy",
  "partner_validation",
  "policy_violation",
  "safety_violation",
  "moderation",
  "nsfw",
  "flagged",
  "safety",
  "sensitive content",
];

const MISMATCH_MARKERS = [
  "aspect ratio",
  "aspect_ratio",
  "unsupported aspect",
  "invalid aspect",
  "duration",
  "unsupported duration",
  "reference count",
  "too many ref",
  "too many image",
  "max_ref",
  "maximum number of",
  "not supported",
  "unsupported",
  "input mismatch",
  "does not support",
  "end frame",
  "end_image",
];

const OPENISH = ["flux", "wan", "happy wan", "happy-wan", "ltx", "qwen", "hunyuan", "fibo", "bria", "stable audio", "cassette"];
const RESTRICTIVE = ["seedance", "veo", "kling", "gemini omni", "nano banana", "ideogram", "hailuo", "minimax"];

function blobOf(model) {
  const row = model || {};
  return `${row.id || ""} ${row.label || ""} ${row.endpoint || ""} ${row.notes || ""}`.toLowerCase();
}

function isOpenish(model) {
  const blob = blobOf(model);
  return OPENISH.some((token) => blob.indexOf(token) >= 0);
}

function isRestrictive(model) {
  const blob = blobOf(model);
  return RESTRICTIVE.some((token) => blob.indexOf(token) >= 0);
}

function maxRefs(model) {
  const limits = (model && model.size_limits) || {};
  const n = Number(limits.max_ref_images != null ? limits.max_ref_images : limits.max_refs);
  return Number.isFinite(n) && n > 0 ? Math.round(n) : 0;
}

function takesVideo(model) {
  const slots = []
    .concat((model && model.required_slots) || [])
    .concat((model && model.optional_slots) || []);
  return slots.indexOf("source_video") >= 0;
}

function supportsEnd(model) {
  return !!(model && model.supports_end_frame);
}

function classifyError(message) {
  const low = String(message || "").toLowerCase();
  if (!low) return "";
  if (POLICY_MARKERS.some((marker) => low.indexOf(marker) >= 0)) return "policy";
  if (MISMATCH_MARKERS.some((marker) => low.indexOf(marker) >= 0)) return "mismatch";
  return "";
}

function fitsSettings(model, settings, slots) {
  const row = model || {};
  const bag = slots || {};
  const aspect = settings && settings.aspect;
  const duration = settings && settings.duration;
  if (aspect && Array.isArray(row.aspect_choices) && row.aspect_choices.length) {
    if (row.aspect_choices.indexOf(aspect) < 0 && aspect !== "Match source" && aspect !== "auto") {
      return false;
    }
  }
  if (duration && Array.isArray(row.duration_enum) && row.duration_enum.length) {
    if (row.duration_enum.indexOf(String(duration)) < 0) return false;
  }
  const refs = Array.isArray(bag.ref_images) ? bag.ref_images.filter(Boolean).length : 0;
  const cap = maxRefs(row);
  if (refs && cap && refs > cap) return false;
  if (bag.end_still && !supportsEnd(row) && (row.optional_slots || []).indexOf("end_still") < 0) {
    return false;
  }
  if (bag.source_video && !takesVideo(row) && !(row.required_slots || []).length) {
    // Text-only models can still run, but clip-capable is preferred separately.
  }
  if ((row.required_slots || []).indexOf("source_video") >= 0 && !bag.source_video) return false;
  if ((row.required_slots || []).indexOf("start_still") >= 0 && !bag.start_still && !refs) return false;
  return true;
}

function scoreModel(model, kind, settings, slots) {
  let score = 0;
  if (fitsSettings(model, settings, slots)) score += 8;
  if (kind === "policy") {
    if (isOpenish(model)) score += 6;
    if (isRestrictive(model)) score -= 3;
  }
  if (kind === "mismatch") {
    const bag = slots || {};
    if (bag.end_still && supportsEnd(model)) score += 4;
    if (bag.source_video && takesVideo(model)) score += 4;
    const refs = Array.isArray(bag.ref_images) ? bag.ref_images.filter(Boolean).length : 0;
    if (refs && maxRefs(model) >= refs) score += 4;
    if (fitsSettings(model, settings, slots)) score += 2;
  }
  return score;
}

function pickAlternatives(models, currentId, kind, settings, slots, limit) {
  const cap = limit == null ? 2 : limit;
  const rows = (models || []).filter((row) => row && row.id && row.id !== currentId);
  const ranked = rows
    .map((row) => ({ row, score: scoreModel(row, kind, settings, slots) }))
    .filter((item) => item.score > 0)
    .sort((a, b) => b.score - a.score);
  const out = [];
  ranked.forEach((item) => {
    if (out.length >= cap) return;
    if (kind === "mismatch" && !fitsSettings(item.row, settings, slots) && ranked.some((other) => fitsSettings(other.row, settings, slots))) {
      return;
    }
    out.push(item.row);
  });
  if (!out.length) {
    rows.slice(0, cap).forEach((row) => out.push(row));
  }
  return out.slice(0, cap);
}

function switchChips(message, models, currentId, settings, slots) {
  const kind = classifyError(message);
  if (!kind) return { kind: "", chips: [] };
  const picks = pickAlternatives(models, currentId, kind, settings, slots, 2);
  return {
    kind,
    chips: picks.map((row) => ({
      id: row.id,
      label: row.label || row.id,
      text: `Switch to ${row.label || row.id}`,
    })),
  };
}

  const api = {
    POLICY_MARKERS,
    MISMATCH_MARKERS,
    classifyError,
    pickAlternatives,
    switchChips,
    isOpenish,
    fitsSettings,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsErrorSwitch = api;
})(typeof window !== "undefined" ? window : null);
