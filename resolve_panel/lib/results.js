"use strict";

const IMAGE_EXT = ["png", "jpg", "jpeg", "webp", "gif", "bmp", "tif", "tiff"];
const VIDEO_EXT = ["mp4", "mov", "webm", "mkv", "m4v"];
const AUDIO_EXT = ["mp3", "wav", "m4a", "aac", "flac", "ogg"];

function pathKey(value) {
  return String(value || "").replace(/\\/g, "/").toLowerCase();
}

function fileName(value) {
  const text = String(value || "");
  const parts = text.split(/[/\\]/);
  return parts[parts.length - 1] || "result";
}

function kindFromName(name) {
  const ext = fileName(name).toLowerCase().split(".").pop();
  if (IMAGE_EXT.indexOf(ext) >= 0) return "image";
  if (ext === "svg") return "svg";
  if (VIDEO_EXT.indexOf(ext) >= 0) return "video";
  if (AUDIO_EXT.indexOf(ext) >= 0) return "audio";
  return "";
}

function shortName(name) {
  const base = fileName(name).replace(/\.[^.]+$/, "");
  const prompt = base.match(/prompt-(.+)$/i);
  let label = prompt ? prompt[1].replace(/[-_]+/g, " ") : base.replace(/[-_]+/g, " ");
  label = label.replace(/\s+/g, " ").trim();
  if (label.length > 28) label = label.slice(0, 26).trim() + "…";
  return label || "result";
}

function itemTime(item) {
  if (!item) return 0;
  if (item.created) {
    const parsed = Date.parse(item.created);
    if (Number.isFinite(parsed)) return parsed;
  }
  const mtime = Number(item.mtime);
  if (Number.isFinite(mtime) && mtime > 0) return mtime * 1000;
  return 0;
}

function inSession(item, sessionStartMs) {
  if (!item) return false;
  if (item.fresh) return true;
  if (sessionStartMs == null) return false;
  return itemTime(item) >= sessionStartMs - 5000;
}

function cardsFromGenerate(body) {
  const payload = body || {};
  const locals = Array.isArray(payload.local_paths) ? payload.local_paths : [];
  const publics = Array.isArray(payload.result_paths) ? payload.result_paths : [];
  const count = Math.max(locals.length, publics.length);
  const now = new Date().toISOString();
  const cards = [];
  for (let i = 0; i < count; i += 1) {
    const local = locals[i] ? String(locals[i]) : "";
    const pub = publics[i] ? String(publics[i]) : "";
    const name = fileName(local || pub);
    const kind = kindFromName(name);
    const url = pub.indexOf("/") === 0 ? pub : "";
    cards.push({
      path: local || pub,
      name: shortName(name),
      filename: name,
      kind,
      url,
      thumb_url: (kind === "image" || kind === "svg") && url ? url : "",
      created: now,
      mtime: Date.now() / 1000,
      fresh: true,
    });
  }
  return cards.filter((card) => card.path);
}

function mergeResults(current, incoming, options) {
  const settings = options || {};
  const byPath = new Map();
  function take(item) {
    if (!item || !item.path) return;
    const key = pathKey(item.path);
    const prev = byPath.get(key) || {};
    byPath.set(key, Object.assign({}, prev, item, { fresh: !!(prev.fresh || item.fresh) }));
  }
  (current || []).forEach(take);
  (incoming || []).forEach(take);
  let rows = Array.from(byPath.values());
  if (settings.sessionOnly) rows = rows.filter((item) => inSession(item, settings.sessionStartMs));
  rows.sort((a, b) => itemTime(b) - itemTime(a));
  const limit = Number(settings.limit) || 0;
  if (limit > 0) rows = rows.slice(0, limit);
  return rows;
}

const api = {
  pathKey,
  fileName,
  kindFromName,
  shortName,
  itemTime,
  inSession,
  cardsFromGenerate,
  mergeResults,
};

if (typeof module === "object" && module.exports) module.exports = api;
if (typeof window !== "undefined") window.aimsResults = api;
