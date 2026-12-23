"use strict";

(function (root) {
  const VIDEO_KINDS = [
    { id: "t2v", label: "Text→Video", title: "Text to video" },
    { id: "i2v", label: "Image→Video", title: "Image to video" },
    { id: "v2v", label: "Video→Video", title: "Video to video / video edit" },
  ];

  function asList(value) {
    return Array.isArray(value) ? value.filter(Boolean) : [];
  }

  function normalizeKind(value) {
    const raw = String(value || "")
      .trim()
      .toLowerCase()
      .replace(/→/g, " ")
      .replace(/[_-]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    if (!raw) return "";
    if (raw === "t2v" || raw === "text video" || raw === "text to video") return "t2v";
    if (raw === "i2v" || raw === "image video" || raw === "image to video") return "i2v";
    if (
      raw === "v2v" ||
      raw === "video video" ||
      raw === "video to video" ||
      raw === "video edit" ||
      raw === "videoedit"
    ) {
      return "v2v";
    }
    return "";
  }

  function kindById(value) {
    const id = normalizeKind(value) || "t2v";
    return VIDEO_KINDS.find((row) => row.id === id) || VIDEO_KINDS[0];
  }

  function inferKind(model, fallback) {
    const row = model || {};
    const required = asList(row.required_slots);
    const mods = asList(row.modalities).map((item) => String(item).toLowerCase());
    const modality = String(row.modality || "").toLowerCase();
    if (required.indexOf("source_video") >= 0 || mods.indexOf("v2v") >= 0 || modality === "v2v") return "v2v";
    if (required.indexOf("start_still") >= 0 || mods.indexOf("i2v") >= 0 || modality === "i2v") return "i2v";
    if (mods.indexOf("t2v") >= 0 || modality === "t2v") return "t2v";
    return normalizeKind(fallback) || "t2v";
  }

  function maxRefs(model) {
    const limits = (model && model.size_limits) || {};
    if (limits.max_ref_images != null || limits.max_refs != null) {
      const n = Number(limits.max_ref_images != null ? limits.max_ref_images : limits.max_refs);
      if (Number.isFinite(n)) return n > 0 ? Math.round(n) : 0;
    }
    const slots = asList(model && model.optional_slots).concat(asList(model && model.required_slots));
    return slots.indexOf("ref_images") >= 0 ? 4 : 0;
  }

  function modelAcceptsImage(model) {
    const row = model || {};
    const slots = asList(row.required_slots).concat(asList(row.optional_slots));
    if (slots.indexOf("start_still") >= 0 || slots.indexOf("end_still") >= 0 || slots.indexOf("ref_images") >= 0) {
      return true;
    }
    return maxRefs(row) > 0;
  }

  function kindAfterItem(currentKind, item, slots, model) {
    const current = normalizeKind(currentKind) || "t2v";
    const kind = String((item && item.kind) || "");
    if (kind === "video") return "v2v";
    if (kind === "image" || kind === "svg" || kind === "") {
      const bag = slots || {};
      if (current === "v2v" && bag.source_video && modelAcceptsImage(model)) return "v2v";
      return "i2v";
    }
    return current;
  }

  function needsClip(kind) {
    return (normalizeKind(kind) || "t2v") === "v2v";
  }

  function needsStart(kind) {
    return (normalizeKind(kind) || "t2v") === "i2v";
  }

  const api = {
    VIDEO_KINDS,
    normalizeKind,
    kindById,
    inferKind,
    modelAcceptsImage,
    kindAfterItem,
    needsClip,
    needsStart,
    maxRefs,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsVideoKinds = api;
})(typeof window !== "undefined" ? window : null);
