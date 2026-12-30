"use strict";

(function (root) {
function asList(value) {
  return Array.isArray(value) ? value.filter(Boolean) : [];
}

function maxRefImages(model) {
  const limits = (model && model.size_limits) || {};
  if (limits.max_ref_images != null || limits.max_refs != null) {
    const raw = limits.max_ref_images != null ? limits.max_ref_images : limits.max_refs;
    const n = Number(raw);
    if (Number.isFinite(n)) return n > 0 ? Math.round(n) : 0;
  }
  const optional = asList(model && model.optional_slots);
  const required = asList(model && model.required_slots);
  if (optional.indexOf("ref_images") >= 0 || required.indexOf("ref_images") >= 0) return 4;
  return 0;
}

function videoKindOf(model, videoKind) {
  const raw = String(videoKind || "")
    .trim()
    .toLowerCase();
  if (raw === "t2v" || raw === "i2v" || raw === "v2v") return raw;
  const required = asList(model && model.required_slots);
  const mods = asList(model && model.modalities).map((item) => String(item).toLowerCase());
  if (required.indexOf("source_video") >= 0 || mods.indexOf("v2v") >= 0) return "v2v";
  if (required.indexOf("start_still") >= 0 || mods.indexOf("i2v") >= 0) return "i2v";
  if (mods.indexOf("t2v") >= 0) return "t2v";
  return "i2v";
}

function pushRefs(plan, refs, required) {
  for (let i = 0; i < refs; i += 1) {
    plan.push({
      id: `ref_images:${i}`,
      role: "ref_images",
      index: i,
      label: `Ref ${i + 1}`,
      accepts: "image",
      optional: required.indexOf("ref_images") < 0 || i > 0,
    });
  }
}

function slotPlan(task, model, audioKind, videoKind) {
  const chosen = model || {};
  const required = asList(chosen.required_slots);
  const optional = asList(chosen.optional_slots);
  const refs = maxRefImages(chosen);
  const end = !!(chosen.supports_end_frame || required.indexOf("end_still") >= 0 || optional.indexOf("end_still") >= 0);
  const plan = [];
  if (task === "extend" || (task === "audio" && audioKind === "video_sfx")) {
    plan.push({ id: "source_video", role: "source_video", label: "Clip", accepts: "video" });
    return plan;
  }
  if (task === "upscale") {
    const kind = String((chosen && chosen.kind) || "").toLowerCase();
    const wantsVideo =
      kind === "video" ||
      required.indexOf("source_video") >= 0 ||
      optional.indexOf("source_video") >= 0;
    const wantsImage =
      kind === "image" ||
      required.indexOf("start_still") >= 0 ||
      optional.indexOf("start_still") >= 0;
    if (wantsVideo && !wantsImage) {
      plan.push({ id: "source_video", role: "source_video", label: "Clip", accepts: "video" });
      return plan;
    }
    if (wantsImage && !wantsVideo) {
      plan.push({ id: "start_still", role: "start_still", label: "Start", accepts: "image" });
      return plan;
    }
    plan.push({ id: "start_still", role: "start_still", label: "Start", accepts: "image" });
    plan.push({ id: "source_video", role: "source_video", label: "Clip", accepts: "video" });
    return plan;
  }
  if (task === "video") {
    const kind = videoKindOf(chosen, videoKind);
    if (kind === "v2v") {
      plan.push({ id: "source_video", role: "source_video", label: "Clip", accepts: "video" });
      if (required.indexOf("start_still") >= 0 || optional.indexOf("start_still") >= 0) {
        plan.push({
          id: "start_still",
          role: "start_still",
          label: "Start",
          accepts: "image",
          optional: required.indexOf("start_still") < 0,
        });
      }
      if (end) {
        plan.push({ id: "end_still", role: "end_still", label: "End", accepts: "image", optional: required.indexOf("end_still") < 0 });
      }
      pushRefs(plan, refs, required);
      return plan;
    }
    if (kind === "t2v") {
      if (required.indexOf("start_still") >= 0 || optional.indexOf("start_still") >= 0) {
        plan.push({
          id: "start_still",
          role: "start_still",
          label: "Start",
          accepts: "image",
          optional: required.indexOf("start_still") < 0,
        });
      }
      pushRefs(plan, refs, required);
      return plan;
    }
    plan.push({
      id: "start_still",
      role: "start_still",
      label: "Start",
      accepts: "image",
      optional: required.indexOf("start_still") < 0 && optional.indexOf("start_still") >= 0,
    });
    if (end) {
      plan.push({ id: "end_still", role: "end_still", label: "End", accepts: "image", optional: required.indexOf("end_still") < 0 });
    }
    if (optional.indexOf("source_video") >= 0 || required.indexOf("source_video") >= 0) {
      plan.push({
        id: "source_video",
        role: "source_video",
        label: "Clip",
        accepts: "video",
        optional: required.indexOf("source_video") < 0,
      });
    }
    pushRefs(plan, refs, required);
    return plan;
  }
  if (required.indexOf("source_video") >= 0) {
    plan.push({ id: "source_video", role: "source_video", label: "Clip", accepts: "video" });
    return plan;
  }
  const wantsStart =
    task === "edit" ||
    required.indexOf("start_still") >= 0 ||
    optional.indexOf("start_still") >= 0 ||
    task === "image";
  if (wantsStart) {
    plan.push({
      id: "start_still",
      role: "start_still",
      label: "Start",
      accepts: "image",
      optional: task === "image" && required.indexOf("start_still") < 0,
    });
  }
  let refCount = task === "audio" ? 0 : refs;
  if ((task === "edit" || task === "image") && wantsStart && refCount > 0) {
    refCount = Math.max(0, refCount - 1);
  }
  pushRefs(plan, refCount, required);
  if (!plan.length) {
    plan.push({ id: "start_still", role: "start_still", label: "Start", accepts: "image", optional: true });
  }
  return plan;
}

function emptySlots() {
  return { start_still: null, end_still: null, source_video: null, ref_images: [] };
}

function cloneSlots(slots) {
  const bag = slots || emptySlots();
  return {
    start_still: bag.start_still || null,
    end_still: bag.end_still || null,
    source_video: bag.source_video || null,
    ref_images: asList(bag.ref_images).slice(),
  };
}

function itemKind(item) {
  return String((item && item.kind) || "");
}

function isImage(item) {
  const kind = itemKind(item);
  return kind === "image" || kind === "svg" || kind === "";
}

function isVideo(item) {
  return itemKind(item) === "video";
}

function readSlot(slots, spec) {
  if (!spec) return null;
  if (spec.role === "ref_images") return (slots.ref_images || [])[spec.index] || null;
  return slots[spec.role] || null;
}

function writeSlot(slots, spec, item) {
  const next = cloneSlots(slots);
  if (!spec) return next;
  if (spec.role === "ref_images") {
    const rows = next.ref_images.slice();
    while (rows.length <= spec.index) rows.push(null);
    rows[spec.index] = item || null;
    next.ref_images = rows.filter(Boolean);
    return next;
  }
  next[spec.role] = item || null;
  return next;
}

function clearSlot(slots, spec) {
  return writeSlot(slots, spec, null);
}

function firstEmpty(plan, slots, item) {
  for (const spec of plan || []) {
    if (readSlot(slots, spec)) continue;
    if (spec.accepts === "video" && !isVideo(item)) continue;
    if (spec.accepts === "image" && isVideo(item)) continue;
    return spec;
  }
  return (plan && plan[0]) || null;
}

function placeItem(slots, plan, item, target) {
  if (!item) return cloneSlots(slots);
  const spec = target || firstEmpty(plan, slots, item);
  if (!spec) return cloneSlots(slots);
  if (spec.accepts === "video" && !isVideo(item) && itemKind(item)) return cloneSlots(slots);
  if (spec.accepts === "image" && isVideo(item)) {
    const clip = (plan || []).find((row) => row.role === "source_video");
    if (clip) return writeSlot(slots, clip, item);
    return cloneSlots(slots);
  }
  return writeSlot(slots, spec, item);
}

function itemStored(slots, item) {
  if (!item || !item.path) return false;
  const bag = cloneSlots(slots);
  const rows = [bag.start_still, bag.end_still, bag.source_video].concat(bag.ref_images || []);
  return rows.some((row) => row && row.path === item.path);
}

function pasteIntoSlots(slots, plan, item) {
  if (!item) {
    return { slots: cloneSlots(slots), placed: false, reason: "The clipboard had no image." };
  }
  if (isVideo(item)) {
    return {
      slots: cloneSlots(slots),
      placed: false,
      reason: "Paste a still image. Drop a video onto the Clip slot.",
    };
  }
  const imagePlan = (plan || []).filter((spec) => spec.accepts === "image");
  if (!imagePlan.length) {
    return {
      slots: cloneSlots(slots),
      placed: false,
      reason: "This task has no image slot. Switch to Image, Edit, or Video, then paste again.",
    };
  }
  let target = imagePlan.find((spec) => !readSlot(slots, spec)) || imagePlan[0];
  const next = placeItem(slots, plan, item, target);
  if (!itemStored(next, item)) {
    return {
      slots: next,
      placed: false,
      reason: "Couldn't place that image in a source slot.",
    };
  }
  return { slots: next, placed: true, slot: target, reason: "" };
}

function visiblePlan(plan, slots) {
  const rows = plan || [];
  const shown = [];
  let addedEmptyRef = false;
  rows.forEach((spec) => {
    if (spec.role !== "ref_images") {
      shown.push(spec);
      return;
    }
    if (readSlot(slots, spec)) {
      shown.push(spec);
      return;
    }
    if (!addedEmptyRef) {
      shown.push(spec);
      addedEmptyRef = true;
    }
  });
  return shown;
}

function reorderSlots(slots, fromSpec, toSpec) {
  if (!fromSpec || !toSpec) return cloneSlots(slots);
  const next = cloneSlots(slots);
  const fromItem = readSlot(next, fromSpec);
  const toItem = readSlot(next, toSpec);
  const swapped = writeSlot(writeSlot(next, fromSpec, toItem), toSpec, fromItem);
  return swapped;
}

function slotPaths(slots) {
  const bag = cloneSlots(slots);
  return {
    start_still: bag.start_still && bag.start_still.path ? bag.start_still.path : "",
    end_still: bag.end_still && bag.end_still.path ? bag.end_still.path : "",
    source_video: bag.source_video && bag.source_video.path ? bag.source_video.path : "",
    ref_images: bag.ref_images.map((row) => row && row.path).filter(Boolean),
  };
}

function primarySource(task, slots, audioKind, videoKind, model) {
  const bag = cloneSlots(slots);
  if (task === "extend" || (task === "audio" && audioKind === "video_sfx")) return bag.source_video;
  if (task === "upscale") {
    const kind = String((model && model.kind) || "").toLowerCase();
    if (kind === "video") return bag.source_video;
    if (kind === "image") return bag.start_still;
    if (bag.source_video && !bag.start_still) return bag.source_video;
    return bag.start_still || bag.source_video;
  }
  if (task === "video") {
    const kind = String(videoKind || "").toLowerCase();
    if (kind === "v2v" || (!kind && bag.source_video && !bag.start_still)) return bag.source_video;
    return bag.start_still || bag.ref_images[0] || null;
  }
  if (task === "edit" || task === "image") return bag.start_still || bag.ref_images[0] || null;
  return bag.start_still || bag.source_video || bag.ref_images[0] || null;
}

function enhanceImagePaths(slots) {
  const bag = cloneSlots(slots);
  const paths = [];
  [bag.start_still, bag.end_still].forEach((row) => {
    if (row && row.path && paths.indexOf(row.path) < 0) paths.push(row.path);
  });
  bag.ref_images.forEach((row) => {
    if (row && row.path && paths.indexOf(row.path) < 0) paths.push(row.path);
  });
  return paths;
}

function normalizeModel(row) {
  const item = row || {};
  return {
    id: item.id,
    label: item.label,
    endpoint: item.endpoint || "",
    aspect_choices: item.aspect_choices || [],
    resolution_choices: item.resolution_choices || item.factor_choices || [],
    duration_enum: item.duration_enum || [],
    default_aspect: item.default_aspect || "",
    default_resolution: item.default_resolution || item.default_factor || "",
    default_duration: item.default_duration || "",
    default_factor: item.default_factor || "",
    supports_audio: !!item.supports_audio,
    supports_mask: !!item.supports_mask,
    supports_end_frame: !!item.supports_end_frame,
    required_slots: asList(item.required_slots),
    optional_slots: asList(item.optional_slots),
    size_limits: item.size_limits && typeof item.size_limits === "object" ? item.size_limits : {},
    kind: item.kind || "",
    notes: item.notes || "",
    mode: item.mode || "",
    modality: item.modality || "",
    modalities: asList(item.modalities),
    duration_min: item.duration_min,
    duration_max: item.duration_max,
  };
}

function compatibleSlots(slots, plan) {
  const next = emptySlots();
  const roles = {};
  (plan || []).forEach((spec) => {
    roles[spec.role] = true;
  });
  const bag = cloneSlots(slots);
  if (roles.start_still) next.start_still = bag.start_still;
  if (roles.end_still) next.end_still = bag.end_still;
  if (roles.source_video) next.source_video = bag.source_video;
  if (roles.ref_images) {
    const max = (plan || []).filter((spec) => spec.role === "ref_images").length;
    next.ref_images = bag.ref_images.slice(0, max || bag.ref_images.length);
  }
  return next;
}

  const api = {
    maxRefImages,
    videoKindOf,
    slotPlan,
    emptySlots,
    cloneSlots,
    readSlot,
    writeSlot,
    clearSlot,
    firstEmpty,
    placeItem,
    itemStored,
    pasteIntoSlots,
    visiblePlan,
    reorderSlots,
    slotPaths,
    primarySource,
    enhanceImagePaths,
    normalizeModel,
    compatibleSlots,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsSlots = api;
})(typeof window !== "undefined" ? window : null);
