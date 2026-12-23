"use strict";

(function (root) {
function asList(value) {
  return Array.isArray(value) ? value.filter(Boolean) : [];
}

function maxRefs(model) {
  const limits = (model && model.size_limits) || {};
  const raw = limits.max_ref_images != null ? limits.max_ref_images : limits.max_refs;
  const n = Number(raw);
  if (Number.isFinite(n) && n > 0) return Math.round(n);
  const slots = asList(model && model.optional_slots).concat(asList(model && model.required_slots));
  if (slots.indexOf("ref_images") >= 0) return 4;
  return 0;
}

function firstSentence(text) {
  const raw = String(text || "").replace(/\s+/g, " ").trim();
  if (!raw) return "";
  const cut = raw.split(/(?<=\.)\s+/)[0] || raw;
  return cut.length > 90 ? `${cut.slice(0, 87).trim()}…` : cut;
}

function inputHint(model, task, audioKind) {
  const row = model || {};
  const required = asList(row.required_slots);
  const optional = asList(row.optional_slots);
  const refs = maxRefs(row);
  const end = !!(row.supports_end_frame || required.indexOf("end_still") >= 0);
  const kind = String(audioKind || row.modality || "").toLowerCase();
  if (task === "audio") {
    if (kind === "video_sfx" || required.indexOf("source_video") >= 0) return "Needs video clip";
    return "Text only";
  }
  if (task === "extend" || required.indexOf("source_video") >= 0 && task !== "video") {
    return "Needs video clip";
  }
  if (task === "upscale") {
    return row.kind === "video" ? "Needs video clip" : "Needs Start image or clip";
  }
  const bits = [];
  if (required.indexOf("start_still") >= 0 || task === "edit" || task === "video") {
    bits.push(end ? "Supports Start + End frame" : "Needs Start image");
  } else if (task === "image" && required.indexOf("start_still") < 0) {
    bits.push(refs > 0 ? "Text or refs" : "Text only");
  }
  if (end && bits[0] !== "Supports Start + End frame") bits.push("Supports Start + End frame");
  if (refs > 1) bits.push(`up to ${refs} refs`);
  else if (refs === 1 && task !== "image") bits.push("1 image");
  if (optional.indexOf("source_video") >= 0 || required.indexOf("source_video") >= 0) {
    if (bits.indexOf("Needs video clip") < 0) bits.push("video clip");
  }
  if (!bits.length) bits.push("Text only");
  return bits.join(" · ");
}

function modelHint(model, task, audioKind) {
  const inputs = inputHint(model, task, audioKind);
  const note = firstSentence(model && model.notes);
  const text = note ? `${inputs} · ${note}` : inputs;
  return {
    text,
    title: [inputs, model && model.notes].filter(Boolean).join(" — "),
  };
}

  const api = {
    maxRefs,
    inputHint,
    modelHint,
    firstSentence,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsModelHints = api;
})(typeof window !== "undefined" ? window : null);
