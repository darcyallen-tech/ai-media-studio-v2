"use strict";

(function (root) {
function pad(value, width) {
  const text = String(Math.max(0, Math.round(Number(value) || 0)));
  return text.length >= width ? text : `${"0".repeat(width - text.length)}${text}`;
}

function formatTimecode(value, fps, dropFrame) {
  const text = String(value == null ? "" : value).trim();
  if (/^\d{2}:\d{2}:\d{2}[:;]\d{2}$/.test(text)) return text.replace(";", dropFrame ? ";" : ":");
  const frames = Number(text);
  if (!Number.isFinite(frames) || frames < 0) return "";
  const rate = Number(fps) > 1 ? Math.round(Number(fps)) : 24;
  const whole = Math.round(frames);
  const ff = whole % rate;
  const totalSeconds = Math.floor(whole / rate);
  const ss = totalSeconds % 60;
  const totalMinutes = Math.floor(totalSeconds / 60);
  const mm = totalMinutes % 60;
  const hh = Math.floor(totalMinutes / 60);
  const sep = dropFrame ? ";" : ":";
  return `${pad(hh, 2)}:${pad(mm, 2)}:${pad(ss, 2)}${sep}${pad(ff, 2)}`;
}

function playheadLabel(item, fps) {
  if (!item) return "Playhead frame";
  if (item.timecode) return formatTimecode(item.timecode, item.fps || fps) || item.timecode;
  if (item.resolve && item.resolve.timecode) {
    return formatTimecode(item.resolve.timecode, item.fps || fps) || item.resolve.timecode;
  }
  const frame = item.record_frame != null ? item.record_frame : item.resolve && item.resolve.record_frame;
  if (frame != null && frame !== "") {
    const stamped = formatTimecode(frame, item.fps || fps);
    if (stamped) return stamped;
  }
  return item.name || "Playhead frame";
}

function pullDisabledReason(state) {
  const row = state || {};
  if (row.preview) return "";
  if (row.starting) return "AI Media Studio is starting.";
  if (!row.connected) return "AI Media Studio is offline.";
  if (row.generating) return "Wait until Generate finishes.";
  return "";
}

function generateDisabledReason(state) {
  const row = state || {};
  if (row.generating) return "";
  if (row.preview) return "";
  if (row.starting) return "AI Media Studio is starting.";
  if (!row.connected) return "AI Media Studio is offline.";
  if (row.problem) return row.problem;
  return "";
}

function rememberEnhance(previous, result) {
  const original = (result && result.original) || previous || "";
  const prompt = (result && result.prompt) || "";
  return {
    original,
    prompt,
    canUndo: !!(original && prompt && original !== prompt),
  };
}

function undoEnhance(state) {
  if (!state || !state.canUndo) return { prompt: (state && state.prompt) || "", canUndo: false, original: "" };
  return { prompt: state.original || "", canUndo: false, original: "" };
}

  const api = {
    formatTimecode,
    playheadLabel,
    pullDisabledReason,
    generateDisabledReason,
    rememberEnhance,
    undoEnhance,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsPanelUx = api;
})(typeof window !== "undefined" ? window : null);
