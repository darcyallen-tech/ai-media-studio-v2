"use strict";

const TASKS = [
  { id: "image", label: "Image" },
  { id: "edit", label: "Edit" },
  { id: "video", label: "Video" },
  { id: "extend", label: "Extend" },
  { id: "audio", label: "Audio" },
  { id: "upscale", label: "Upscale" },
];

function nanoCard(endpoint) {
  const ep = String(endpoint || "").toLowerCase();
  if (ep.includes("svg-layering")) return "svg";
  if (ep.includes("layer-decomposition")) return "layers";
  if (ep.includes("dense-perception")) return "perception";
  return "";
}

function nanoExtra(endpoint, fields) {
  const card = nanoCard(endpoint);
  const input = fields || {};
  if (card === "svg") return { thinking_level: input.thinking || "medium" };
  if (card === "layers") {
    const notes = String(input.notes || "")
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    const extra = {
      thinking_level: input.thinking || "high",
      num_layers: Number(input.layers) || 4,
    };
    if (notes.length) extra.layers = notes;
    return extra;
  }
  if (card === "perception") {
    const extra = {
      task: input.perception || "metric_depth",
      thinking_level: "high",
    };
    if (extra.task === "instance_segmentation" && String(input.target || "").trim()) {
      extra.target = String(input.target).trim();
    }
    return extra;
  }
  return null;
}

function videoKindOf(value) {
  const raw = String(value || "")
    .trim()
    .toLowerCase();
  if (raw === "t2v" || raw === "i2v" || raw === "v2v") return raw;
  return "";
}

function sourceFor(task, sources, audioKind, videoKind) {
  const bag = sources || {};
  const kind = videoKindOf(videoKind);
  if (bag.start_still || bag.end_still || bag.source_video || (bag.ref_images && bag.ref_images.length)) {
    if (task === "extend" || (task === "audio" && audioKind === "video_sfx") || (task === "video" && kind === "v2v")) {
      return bag.source_video && bag.source_video.path
        ? bag.source_video
        : bag.source_video
          ? { path: bag.source_video, kind: "video" }
          : null;
    }
    const start = bag.start_still && (bag.start_still.path || bag.start_still);
    if (task === "upscale") {
      if (bag.source_video && !bag.start_still) {
        return typeof bag.source_video === "string" ? { path: bag.source_video, kind: "video" } : bag.source_video;
      }
      if (bag.start_still) return typeof bag.start_still === "string" ? { path: bag.start_still, kind: "image" } : bag.start_still;
      if (bag.source_video) return typeof bag.source_video === "string" ? { path: bag.source_video, kind: "video" } : bag.source_video;
    }
    if (start) return typeof bag.start_still === "string" ? { path: bag.start_still, kind: "image" } : bag.start_still;
    if (bag.ref_images && bag.ref_images[0]) {
      const first = bag.ref_images[0];
      return typeof first === "string" ? { path: first, kind: "image" } : first;
    }
  }
  const rows = [bag.used, bag.frame, bag.clip].filter(Boolean);
  const images = rows.filter((row) => row.kind === "image" || row.kind === "svg");
  const videos = rows.filter((row) => row.kind === "video");
  if (task === "edit") return images[0] || null;
  if (task === "video" && kind === "v2v") return videos[0] || null;
  if (task === "video") return images[0] || null;
  if (task === "extend") return videos[0] || null;
  if (task === "upscale") return images[0] || videos[0] || null;
  if (task === "audio" && audioKind === "video_sfx") return videos[0] || null;
  return null;
}

function pathOf(value) {
  if (!value) return "";
  if (typeof value === "string") return value;
  return value.path ? String(value.path) : "";
}

function slotsFrom(task, source, settings) {
  const input = settings || {};
  if (input.slots && typeof input.slots === "object") {
    const given = input.slots;
    const slots = {};
    if (given.start_still) slots.start_still = pathOf(given.start_still);
    if (given.end_still) slots.end_still = pathOf(given.end_still);
    if (given.source_video) slots.source_video = pathOf(given.source_video);
    const refs = Array.isArray(given.ref_images) ? given.ref_images.map(pathOf).filter(Boolean) : [];
    if (refs.length) slots.ref_images = refs;
    return slots;
  }
  if (source && (source.start_still || source.end_still || source.source_video || source.ref_images)) {
    return slotsFrom(task, null, { slots: source });
  }
  const slots = {};
  if (task === "edit" && source) slots.start_still = source.path;
  if (task === "video" && source) {
    const kind = videoKindOf(input.videoKind);
    if (kind === "v2v" || source.kind === "video") slots.source_video = source.path;
    else slots.start_still = source.path;
  }
  if (task === "extend" && source) slots.source_video = source.path;
  if (task === "audio" && input.audioKind === "video_sfx" && source) {
    slots.source_video = source.path;
  }
  return slots;
}

function missingSource(task, source, audioKind, videoKind) {
  if (task === "edit" && !source) return "Pull a still or the playhead frame first. Edit needs a picture.";
  if (task === "extend" && !source) return "Pull a clip first. Extend needs a video.";
  if (task === "upscale" && !source) return "Pull a still or a clip first. Upscale needs a source.";
  if (task === "audio" && audioKind === "video_sfx" && !source) {
    return "Pull a clip first. Video SFX needs a video.";
  }
  const kind = videoKindOf(videoKind);
  if (task === "video" && kind === "i2v" && !source) {
    return "Pull a still or the playhead frame first. Image→Video needs a picture.";
  }
  if (task === "video" && kind === "v2v" && !source) {
    return "Pull a clip first. Video→Video needs a video.";
  }
  return "";
}

function catalogQuery(task, source, audioKind, videoKind) {
  if (task === "upscale") {
    return {
      mode: "tool",
      modality: "upscale",
      kind: "all",
    };
  }
  if (task === "edit") return { mode: "image", modality: "i2i" };
  if (task === "video") {
    const kind = videoKindOf(videoKind);
    if (kind) return { mode: "video", modality: kind };
    if (source && source.kind === "video") return { mode: "video", modality: "v2v" };
    return { mode: "video", modality: source ? "i2v" : "t2v" };
  }
  if (task === "extend") return { mode: "video", modality: "extend" };
  if (task === "audio") return { mode: "audio", modality: audioKind || "music" };
  return { mode: "image", modality: "t2i" };
}

function buildRequest(task, model, settings, source) {
  const chosen = model || {};
  const input = settings || {};
  if (task === "upscale") {
    const slots = (input.slots && typeof input.slots === "object" ? input.slots : null) || {};
    const modelKind = String(chosen.kind || "").toLowerCase();
    const wantVideo =
      modelKind === "video" ||
      (modelKind !== "image" && source && source.kind === "video");
    const clipPath = pathOf(slots.source_video) || (source && source.kind === "video" ? source.path : "");
    const stillPath = pathOf(slots.start_still) || (source && source.kind !== "video" ? source.path : "");
    return {
      route: "tool",
      body: {
        category: "upscale",
        model_id: chosen.id,
        source_path: wantVideo ? clipPath : stillPath,
        kind: wantVideo ? "video" : "image",
        factor: input.resolution || chosen.default_factor || null,
        prompt: input.prompt || null,
      },
    };
  }
  const query = catalogQuery(task, source, input.audioKind, input.videoKind);
  const slots = slotsFrom(task, source, input);
  if (input.maskPath) slots.mask = input.maskPath;
  const extra = nanoExtra(chosen.endpoint, input.nano) || {};
  const variations = Number(input.variations) || 1;
  return {
    route: "generate",
    body: {
      mode: query.mode,
      modality: query.modality,
      model_id: chosen.id || "",
      prompt: input.prompt || "",
      surface: "resolve-panel",
      params: {
        duration: input.duration || null,
        aspect: input.aspect || null,
        resolution: input.resolution || null,
        audio_on: Boolean(input.audioOn),
        negative_prompt: input.negative || null,
        num_images: variations > 1 ? variations : null,
        extra,
      },
      slots,
    },
  };
}

module.exports = {
  TASKS,
  nanoCard,
  nanoExtra,
  sourceFor,
  missingSource,
  catalogQuery,
  buildRequest,
  slotsFrom,
  videoKindOf,
};
