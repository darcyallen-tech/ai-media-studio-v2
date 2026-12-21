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

function sourceFor(task, sources, audioKind) {
  const bag = sources || {};
  const rows = [bag.used, bag.frame, bag.clip].filter(Boolean);
  const images = rows.filter((row) => row.kind === "image" || row.kind === "svg");
  const videos = rows.filter((row) => row.kind === "video");
  if (task === "edit") return images[0] || null;
  if (task === "video") return images[0] || null;
  if (task === "extend") return videos[0] || null;
  if (task === "upscale") return images[0] || videos[0] || null;
  if (task === "audio" && audioKind === "video_sfx") return videos[0] || null;
  return null;
}

function missingSource(task, source, audioKind) {
  if (task === "edit" && !source) return "Pull a still or the playhead frame first. Edit needs a picture.";
  if (task === "extend" && !source) return "Pull a clip first. Extend needs a video.";
  if (task === "upscale" && !source) return "Pull a still or a clip first. Upscale needs a source.";
  if (task === "audio" && audioKind === "video_sfx" && !source) {
    return "Pull a clip first. Video SFX needs a video.";
  }
  return "";
}

function catalogQuery(task, source, audioKind) {
  if (task === "upscale") {
    return {
      mode: "tool",
      modality: "upscale",
      kind: source && source.kind === "video" ? "video" : "image",
    };
  }
  if (task === "edit") return { mode: "image", modality: "i2i" };
  if (task === "video") return { mode: "video", modality: source ? "i2v" : "t2v" };
  if (task === "extend") return { mode: "video", modality: "extend" };
  if (task === "audio") return { mode: "audio", modality: audioKind || "music" };
  return { mode: "image", modality: "t2i" };
}

function buildRequest(task, model, settings, source) {
  const chosen = model || {};
  const input = settings || {};
  if (task === "upscale") {
    return {
      route: "tool",
      body: {
        category: "upscale",
        model_id: chosen.id,
        source_path: source ? source.path : "",
        kind: source && source.kind === "video" ? "video" : "image",
        factor: input.resolution || chosen.default_factor || null,
        prompt: input.prompt || null,
      },
    };
  }
  const query = catalogQuery(task, source, input.audioKind);
  const slots = {};
  if (task === "edit" && source) slots.start_still = source.path;
  if (task === "video" && source) slots.start_still = source.path;
  if (task === "extend" && source) slots.source_video = source.path;
  if (task === "audio" && input.audioKind === "video_sfx" && source) {
    slots.source_video = source.path;
  }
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
};
