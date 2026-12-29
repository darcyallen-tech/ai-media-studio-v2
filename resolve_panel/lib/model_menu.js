"use strict";

(function (root) {
  const V2V_GROUPS = [
    "Edit & Restyle",
    "VFX, Relight & Reframe",
    "Lipsync",
    "Other V2V",
  ];

  const EDIT_IDS = [
    "happy wan prime edit",
    "happy wan us prime edit",
    "kling v4 edit",
    "kling v4 flash edit",
    "ray 3.2 v2v",
    "gemini omni 1.2 edit",
    "muse video 2 edit",
    "grok imagine edit video",
    "ltx 2.5 layout",
    "ltx retake",
    "h3 max recast",
  ];

  const VFX_IDS = [
    "h3 max relight",
    "h3 max reframe",
    "ltx 2.5 reframe",
    "ltx 2.3 quality outpaint",
    "ltx 2.5 hdr",
    "ltx 2.5 compositing",
    "ltx 2.5 alpha",
  ];

  const LIPSYNC_IDS = ["sync 3 lipsync", "descript lipsync 2.5"];

  function blob(row) {
    const item = row || {};
    return [item.id, item.label, item.endpoint, item.source_key, item.key]
      .map((part) => String(part || "").toLowerCase())
      .join(" ");
  }

  function displayLabel(label) {
    return String(label || "")
      .replace(/^video\s*·\s*/i, "")
      .trim();
  }

  function matchesAny(text, needles) {
    return needles.some((needle) => text.indexOf(needle) >= 0);
  }

  function v2vGroup(row) {
    const text = blob(row);
    if (
      matchesAny(text, LIPSYNC_IDS) ||
      text.indexOf("lipsync") >= 0 ||
      text.indexOf("lip sync") >= 0
    ) {
      return "Lipsync";
    }
    if (
      matchesAny(text, VFX_IDS) ||
      text.indexOf("relight") >= 0 ||
      text.indexOf("reframe") >= 0 ||
      text.indexOf("outpaint") >= 0 ||
      text.indexOf("sdr to hdr") >= 0 ||
      text.indexOf("/hdr") >= 0 ||
      text.indexOf("composit") >= 0 ||
      text.indexOf("alpha") >= 0
    ) {
      return "VFX, Relight & Reframe";
    }
    if (
      matchesAny(text, EDIT_IDS) ||
      text.indexOf("edit video") >= 0 ||
      text.indexOf("edit-video") >= 0 ||
      text.indexOf("layout-to-render") >= 0 ||
      text.indexOf("layout to render") >= 0 ||
      text.indexOf("retake") >= 0 ||
      text.indexOf("recast") >= 0 ||
      text.indexOf("restyle") >= 0
    ) {
      return "Edit & Restyle";
    }
    return "Other V2V";
  }

  function groupedV2VModels(models) {
    const buckets = {};
    V2V_GROUPS.forEach((name) => {
      buckets[name] = [];
    });
    (models || []).forEach((row) => {
      if (!row) return;
      const group = v2vGroup(row);
      (buckets[group] || buckets["Other V2V"]).push(row);
    });
    return V2V_GROUPS.map((name) => ({ label: name, models: buckets[name] })).filter(
      (group) => group.models.length,
    );
  }

  function upscaleKind(row) {
    const item = row || {};
    const kind = String(item.kind || "").toLowerCase();
    if (kind === "video" || kind === "image") return kind;
    const required = Array.isArray(item.required_slots) ? item.required_slots : [];
    if (required.indexOf("source_video") >= 0) return "video";
    const text = blob(item);
    if (text.indexOf("video") >= 0 || text.indexOf("upscale video") >= 0) return "video";
    return "image";
  }

  function groupedUpscaleModels(models) {
    const image = [];
    const video = [];
    (models || []).forEach((row) => {
      if (!row) return;
      if (upscaleKind(row) === "video") video.push(row);
      else image.push(row);
    });
    return [
      { label: "Image Upscalers", models: image },
      { label: "Video Upscalers", models: video },
    ].filter((group) => group.models.length);
  }

  function paintGroups(select, groups) {
    groups.forEach((group) => {
      const box = document.createElement("optgroup");
      box.label = group.label;
      group.models.forEach((row) => {
        const option = document.createElement("option");
        option.value = row.id;
        option.textContent = displayLabel(row.label || row.id);
        box.appendChild(option);
      });
      select.appendChild(box);
    });
  }

  function paintModelSelect(select, models, options) {
    if (!select) return "";
    const opts = options || {};
    const rows = Array.isArray(models) ? models : [];
    const grouped = Boolean(opts.groupV2V);
    const groupedUpscale = Boolean(opts.groupUpscale);
    if (typeof select.replaceChildren === "function") select.replaceChildren();
    else {
      select.innerHTML = "";
      if (Array.isArray(select.children)) select.children.length = 0;
    }
    if (grouped) {
      paintGroups(select, groupedV2VModels(rows));
    } else if (groupedUpscale) {
      paintGroups(select, groupedUpscaleModels(rows));
    } else {
      rows.forEach((row) => {
        const option = document.createElement("option");
        option.value = row.id;
        option.textContent = displayLabel(row.label || row.id);
        select.appendChild(option);
      });
    }
    if (opts.selectedId) select.value = opts.selectedId;
    return select.value;
  }

  const api = {
    V2V_GROUPS,
    displayLabel,
    v2vGroup,
    groupedV2VModels,
    upscaleKind,
    groupedUpscaleModels,
    paintModelSelect,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsModelMenu = api;
})(typeof window !== "undefined" ? window : typeof global !== "undefined" ? global : null);
