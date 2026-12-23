"use strict";

(function (root) {
function asList(value) {
  return Array.isArray(value) ? value.filter(Boolean) : [];
}

function contextFromStatus(status) {
  const resolve = (status && status.resolve) || status || {};
  return {
    project: String(resolve.project || "").trim(),
    timeline: String(resolve.timeline || "").trim(),
  };
}

function isResolveSourced(item) {
  if (!item) return false;
  if (item.fromResolve) return true;
  const link = item.resolve;
  if (!link || typeof link !== "object") return false;
  return !!(link.clip_id || link.clip_name || link.record_frame != null || link.timeline || link.project);
}

function slotItems(slots) {
  const bag = slots || {};
  return [bag.start_still, bag.end_still, bag.source_video].concat(asList(bag.ref_images));
}

function hasResolveSources(slots) {
  return slotItems(slots).some(isResolveSourced);
}

function stampItem(item, context) {
  if (!item) return item;
  const next = Object.assign({}, item);
  const ctx = context || {};
  next.fromResolve = true;
  next.resolve = Object.assign({}, item.resolve || {}, {
    project: ctx.project || (item.resolve && item.resolve.project) || "",
    timeline: ctx.timeline || (item.resolve && item.resolve.timeline) || "",
  });
  return next;
}

function recordContext(previous, status, slots) {
  const current = contextFromStatus(status);
  if (!hasResolveSources(slots)) return previous || null;
  if (previous && previous.project && previous.timeline) return previous;
  if (!current.project && !current.timeline) return previous || null;
  return current;
}

function detectChange(recorded, status, slots) {
  if (!recorded || !hasResolveSources(slots)) return null;
  const current = contextFromStatus(status);
  if (!current.project && !current.timeline) return null;
  const projectChanged = recorded.project && current.project && recorded.project !== current.project;
  const timelineChanged = recorded.timeline && current.timeline && recorded.timeline !== current.timeline;
  if (!projectChanged && !timelineChanged) return null;
  const nextName = timelineChanged ? current.timeline : current.project;
  const oldName = timelineChanged ? recorded.timeline : recorded.project;
  const kind = timelineChanged ? "Timeline" : "Project";
  return {
    project: current.project,
    timeline: current.timeline,
    oldProject: recorded.project,
    oldTimeline: recorded.timeline,
    message: `${kind} changed to "${nextName}" — sources are from "${oldName}"`,
  };
}

function dismissKey(change) {
  if (!change) return "";
  return `${change.oldProject || ""}|${change.oldTimeline || ""}|${change.project || ""}|${change.timeline || ""}`;
}

function timelineSendNote(resultContext, current, destination) {
  if (destination !== "timeline") return "";
  const from = resultContext || {};
  const now = current || {};
  if (!from.timeline && !from.project) return "";
  const timelineDiff = from.timeline && now.timeline && from.timeline !== now.timeline;
  const projectDiff = from.project && now.project && from.project !== now.project;
  if (!timelineDiff && !projectDiff) {
    if (now.timeline) return `Target timeline: "${now.timeline}".`;
    return "";
  }
  const target = now.timeline || now.project || "the current timeline";
  const origin = from.timeline || from.project;
  return `Target timeline: "${target}". This result was generated on "${origin}".`;
}

function stampResult(item, context) {
  if (!item) return item;
  const ctx = context || {};
  return Object.assign({}, item, {
    generatedOn: {
      project: ctx.project || "",
      timeline: ctx.timeline || "",
    },
  });
}

  const api = {
    contextFromStatus,
    isResolveSourced,
    hasResolveSources,
    stampItem,
    recordContext,
    detectChange,
    dismissKey,
    timelineSendNote,
    stampResult,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsTimelineWatch = api;
})(typeof window !== "undefined" ? window : null);
