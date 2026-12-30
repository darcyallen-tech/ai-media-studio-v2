"use strict";

(function (root) {
const RAW_MARKERS = [
  "falclienthttperror",
  "raw fal:",
  "x-fal-served-from",
  "docs.fal.ai/errors",
  "unprocessable entity",
];

function looksLikeFalDump(text) {
  const low = String(text || "").toLowerCase();
  if (!low) return false;
  if (RAW_MARKERS.some((marker) => low.indexOf(marker) >= 0)) return true;
  return /['"]msg['"]\s*:/.test(low) && (low.indexOf("422") >= 0 || low.indexOf("value_error") >= 0);
}

function unique(items) {
  const seen = {};
  const out = [];
  (items || []).forEach((item) => {
    const key = String(item || "").trim();
    if (!key || seen[key]) return;
    seen[key] = true;
    out.push(key);
  });
  return out;
}

function extractMsgs(text) {
  const raw = String(text || "");
  const msgs = [];
  const re = /['"]msg['"]\s*:\s*['"]([^'"]+)['"]/gi;
  let match = re.exec(raw);
  while (match) {
    msgs.push(match[1].trim());
    match = re.exec(raw);
  }
  return unique(msgs);
}

function extractField(text) {
  const raw = String(text || "");
  const loc = raw.match(/['"]loc['"]\s*:\s*\[[^\]]*['"]([a-z0-9_]+)['"]\s*\]/i);
  if (loc) return loc[1];
  const input = raw.match(/['"]input['"]\s*:\s*['"]([^'"]+)['"]/i);
  return input ? "" : "";
}

function extractTarget(text) {
  const raw = String(text || "");
  const input = raw.match(/['"]input['"]\s*:\s*['"](\d{3,4}p)['"]/i);
  if (input) return input[1];
  const named = raw.match(/\b(720p|1080p|1440p|2160p)\b/i);
  return named ? named[1] : "";
}

function modelLabel(text) {
  const raw = String(text || "");
  if (/seedvr2 video upscale/i.test(raw) || /seedvr\/upscale\/video/i.test(raw)) {
    return "SeedVR2 Video Upscale";
  }
  if (/seedvr upscale/i.test(raw) || /seedvr\/upscale\/image/i.test(raw)) {
    return "SeedVR Upscale";
  }
  const labeled = raw.match(/^([A-Za-z0-9][^:]{2,60}):\s/);
  if (labeled && !/falclient|raw fal|fal \(/i.test(labeled[1])) return labeled[1].trim();
  return "";
}

function humanize(msg, raw) {
  const text = String(msg || "").trim();
  const low = text.toLowerCase();
  if (low.indexOf("already at or larger than the target resolution") >= 0) {
    const target = extractTarget(raw) || "the selected target";
    const media = /video|clip|seedvr\/upscale\/video/i.test(raw) ? "video" : "source";
    return `The ${media} is already at or larger than ${target}. Pick a higher target resolution or use factor mode.`;
  }
  return text.replace(/\s+/g, " ");
}

function stripNoise(text) {
  return String(text || "")
    .replace(/https?:\/\/docs\.fal\.ai\/errors\S*/gi, "")
    .replace(/x-fal-served-from['":\s]*[^,\]\s]*/gi, "")
    .replace(/args=\([\s\S]*$/i, "")
    .replace(/RAW fal:\s*/gi, "")
    .replace(/\s+/g, " ")
    .trim();
}

function formatPanelError(text) {
  const raw = String(text || "").trim();
  if (!raw) return "";
  if (!looksLikeFalDump(raw)) return raw;
  const msgs = extractMsgs(raw);
  const field = extractField(raw);
  let sentence = msgs.length ? humanize(msgs[0], raw) : "";
  if (!sentence) {
    const cleaned = stripNoise(raw)
      .replace(/FalClientHTTPError:\s*/gi, "")
      .replace(/fal \([^)]+\):\s*/gi, "")
      .replace(/Request rejected by the model \(invalid input\)\.\s*/gi, "");
    sentence = cleaned.split("|")[0].trim();
  }
  if (field && sentence.toLowerCase().indexOf(field.replace(/_/g, " ")) < 0 && msgs.length && sentence === msgs[0]) {
    sentence = `${field}: ${sentence}`;
  }
  if (sentence && !/[.!?]$/.test(sentence)) sentence += ".";
  const label = modelLabel(raw);
  if (label && sentence.toLowerCase().indexOf(label.toLowerCase()) !== 0) {
    return `${label}: ${sentence}`;
  }
  return sentence || stripNoise(raw);
}

  const api = {
    looksLikeFalDump,
    formatPanelError,
    extractMsgs,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsErrors = api;
})(typeof window !== "undefined" ? window : null);
