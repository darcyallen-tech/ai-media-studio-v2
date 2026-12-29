"use strict";

(function (root) {
function asList(value) {
  return Array.isArray(value) ? value.filter(Boolean) : [];
}

function mediaSummary(slots) {
  const bag = slots || {};
  const rows = [];
  if (bag.start_still) rows.push({ role: "start", kind: bag.start_still.kind || "image" });
  if (bag.end_still) rows.push({ role: "end", kind: bag.end_still.kind || "image" });
  if (bag.source_video) rows.push({ role: "clip", kind: bag.source_video.kind || "video" });
  asList(bag.ref_images).forEach((item) => {
    rows.push({ role: "refs", kind: (item && item.kind) || "image" });
  });
  const images = rows.filter((row) => row.kind !== "video" && row.kind !== "audio").length;
  const videos = rows.filter((row) => row.kind === "video" || row.role === "clip").length;
  const audios = rows.filter((row) => row.kind === "audio").length;
  return {
    slots: rows,
    start: !!bag.start_still,
    end: !!bag.end_still,
    clip: !!bag.source_video,
    refs: asList(bag.ref_images).length,
    images,
    videos,
    audios,
    kinds: [images ? "image" : "", videos ? "video" : "", audios ? "audio" : ""].filter(Boolean),
    counts: {
      image: images,
      video: videos,
      audio: audios,
      refs: asList(bag.ref_images).length,
    },
  };
}

function readRecommendation(result) {
  if (!result || result.ok === false) return null;
  const id = String(result.recommended_model_id || "").trim();
  if (!id) return null;
  return {
    id,
    label: String(result.recommended_label || id),
    reason: String(result.recommended_reason || "").trim(),
    tab: String(result.recommended_tab || "").trim(),
    modality: String(result.recommended_modality || "").trim(),
  };
}

function chipText(rec) {
  if (!rec) return "";
  const name = rec.label || rec.id;
  return rec.reason ? `Try ${name} — ${rec.reason}` : `Try ${name}`;
}

function tabForModel(model, fallback) {
  const row = model || {};
  const mode = String(row.mode || "");
  const mods = asList(row.modalities).map((item) => String(item).toLowerCase());
  const modality = String(row.modality || "").toLowerCase();
  if (mode === "audio" || ["music", "sfx", "video_sfx", "voiceover"].indexOf(modality) >= 0) return "audio";
  if (mode === "tool" || modality === "upscale" || mods.indexOf("upscale") >= 0) return "upscale";
  if (mods.indexOf("extend") >= 0 || modality === "extend") return "extend";
  if (mode === "video" || mods.some((item) => ["t2v", "i2v", "r2v", "v2v", "bridge"].indexOf(item) >= 0)) {
    return "video";
  }
  if (mods.some((item) => ["i2i", "r2i", "region"].indexOf(item) >= 0) || modality === "i2i") return "edit";
  return fallback || "image";
}

function audioKindForModel(model, fallback) {
  const modality = String((model && (model.modality || (model.modalities && model.modalities[0]))) || "").toLowerCase();
  if (modality === "video_sfx" || modality === "sfx" || modality === "music" || modality === "voiceover") {
    return modality;
  }
  return fallback || "music";
}

function videoKindForModel(model, fallback) {
  const row = model || {};
  const mods = asList(row.modalities).map((item) => String(item).toLowerCase());
  const modality = String(row.modality || "").toLowerCase();
  if (mods.indexOf("v2v") >= 0 || modality === "v2v") return "v2v";
  if (mods.indexOf("i2v") >= 0 || modality === "i2v") return "i2v";
  if (mods.indexOf("t2v") >= 0 || modality === "t2v") return "t2v";
  const required = asList(row.required_slots);
  if (required.indexOf("source_video") >= 0) return "v2v";
  if (required.indexOf("start_still") >= 0) return "i2v";
  return fallback || "t2v";
}

function preserveSlots(slots) {
  const bag = slots || {};
  return {
    start_still: bag.start_still || null,
    end_still: bag.end_still || null,
    source_video: bag.source_video || null,
    ref_images: asList(bag.ref_images).slice(),
  };
}

function switchState(state, rec, catalog) {
  const current = state || {};
  const models = catalog || current.models || [];
  const target = models.find((row) => row.id === (rec && rec.id)) || null;
  const nextTask = (rec && rec.tab) || tabForModel(target, current.task);
  const nextKind = nextTask === "audio" ? audioKindForModel(target, current.audioKind) : current.audioKind;
  const nextVideo =
    nextTask === "video"
      ? videoKindForModel(target, (rec && rec.modality) || current.videoKind)
      : current.videoKind;
  return {
    task: nextTask || current.task,
    audioKind: nextKind,
    videoKind: nextVideo || current.videoKind || "t2v",
    modelId: (rec && rec.id) || current.modelId,
    prompt: current.prompt || "",
    slots: preserveSlots(current.slots),
    enhanceUndo: current.enhanceUndo,
    switched: !!target || !!(rec && rec.id),
    model: target,
  };
}

  const api = {
    mediaSummary,
    readRecommendation,
    chipText,
    tabForModel,
    audioKindForModel,
    videoKindForModel,
    preserveSlots,
    switchState,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsEnhanceRec = api;
})(typeof window !== "undefined" ? window : null);
