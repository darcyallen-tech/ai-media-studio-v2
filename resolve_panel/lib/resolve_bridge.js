"use strict";

const NOTHING =
  "Nothing is selected on the timeline, and there's no clip under the playhead. Select a clip, or park the playhead on one, then try again.";

function asPromise(value) {
  if (value && typeof value.then === "function") return value;
  return Promise.resolve(value);
}

async function call(obj, name, ...args) {
  if (!obj || typeof obj[name] !== "function") return null;
  try {
    return await asPromise(obj[name](...args));
  } catch (err) {
    return null;
  }
}

function asList(value) {
  if (value == null) return [];
  if (Array.isArray(value)) return value.filter((row) => row != null);
  if (typeof value === "object") {
    return Object.keys(value)
      .map((key) => value[key])
      .filter((row) => row != null);
  }
  return [value];
}

function numberOrNull(value) {
  if (typeof value === "boolean" || value == null || value === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function timecodeToFrame(timecode, fps) {
  const text = String(timecode || "").trim().replace(";", ":");
  const parts = text.split(":");
  if (parts.length !== 4) return null;
  const nums = parts.map((part) => Number(part));
  if (nums.some((n) => !Number.isFinite(n))) return null;
  const rate = fps > 1 ? fps : 24;
  return Math.round((nums[0] * 3600 + nums[1] * 60 + nums[2]) * rate + nums[3]);
}

async function clipProps(poolItem) {
  const all = await call(poolItem, "GetClipProperty");
  if (all && typeof all === "object" && !Array.isArray(all) && Object.keys(all).length) return all;
  const out = {};
  for (const key of ["File Path", "FilePath", "Proxy Media Path", "FPS", "Frames", "Clip Name"]) {
    const value = await call(poolItem, "GetClipProperty", key);
    if (value && typeof value === "object" && !Array.isArray(value)) Object.assign(out, value);
    else if (value != null && value !== "") out[key] = value;
  }
  return out;
}

function fileFromProps(props) {
  const bag = props || {};
  const found = [];
  for (const key of ["File Path", "FilePath", "Proxy Media Path"]) {
    const raw = String(bag[key] || "").trim().replace(/^"|"$/g, "");
    if (raw) found.push({ key, path: raw });
  }
  const original = found.find((row) => row.key !== "Proxy Media Path");
  if (original) return { path: original.path, proxy: false };
  if (found.length) return { path: found[0].path, proxy: true };
  return null;
}

async function openProject(resolve) {
  const manager = await call(resolve, "GetProjectManager");
  const project = await call(manager, "GetCurrentProject");
  if (!project) {
    return { error: "No project is open in Resolve. Open or create a project, then try again." };
  }
  const timeline = await call(project, "GetCurrentTimeline");
  if (!timeline) {
    return { error: "No timeline is open in Resolve. Open a timeline, then try again." };
  }
  return { project, timeline };
}

async function hostStatus(resolve) {
  const version = String((await call(resolve, "GetVersionString")) || "");
  const product = String((await call(resolve, "GetProductName")) || "");
  const manager = await call(resolve, "GetProjectManager");
  const project = await call(manager, "GetCurrentProject");
  const projectName = String((await call(project, "GetName")) || "");
  const timeline = await call(project, "GetCurrentTimeline");
  const timelineName = String((await call(timeline, "GetName")) || "");
  const bits = [product, version].filter(Boolean).join(" ");
  const where = [projectName, timelineName].filter(Boolean).join(" · ");
  const detail = [bits, where].filter(Boolean).join(" · ");
  return {
    inside: true,
    version,
    product,
    project: projectName,
    timeline: timelineName,
    detail: detail ? `Resolve: ${detail}` : "Resolve: connected.",
  };
}

async function describeItem(item, timeline) {
  const name = String((await call(item, "GetName")) || "").trim() || "clip";
  const pool = await call(item, "GetMediaPoolItem");
  if (!pool) {
    return {
      ok: false,
      message: `“${name}” isn't a media file. Titles, generators, and transitions can't be pulled. Select a clip that points at a file, or use Playhead frame.`,
    };
  }
  const props = await clipProps(pool);
  const file = fileFromProps(props);
  if (!file) {
    return {
      ok: false,
      message: `“${name}” has no file path in the Media Pool. It may be a title, generator, or compound clip.`,
    };
  }
  const track = await call(item, "GetTrackTypeAndIndex");
  const trackIndex = Array.isArray(track) ? numberOrNull(track[1]) : null;
  const timelineName = String((await call(timeline, "GetName")) || "");
  return {
    ok: true,
    proxy: file.proxy,
    payload: {
      path: file.path,
      label: name,
      clip_name: name,
      clip_id: String((await call(item, "GetUniqueId")) || ""),
      start_frame: numberOrNull(await call(item, "GetSourceStartFrame")),
      end_frame: numberOrNull(await call(item, "GetSourceEndFrame")),
      left_offset: numberOrNull(await call(item, "GetLeftOffset")),
      right_offset: numberOrNull(await call(item, "GetRightOffset")),
      total_frames: numberOrNull(props.Frames),
      fps: numberOrNull(props.FPS),
      record_frame: numberOrNull(await call(item, "GetStart")),
      track_index: trackIndex,
      timeline: timelineName,
      frame_still: false,
    },
  };
}

async function selectedClip(resolve) {
  const ctx = await openProject(resolve);
  if (ctx.error) return { ok: false, message: ctx.error };
  const selected = asList(await call(ctx.timeline, "GetSelectedClips"));
  let item = null;
  for (const candidate of selected) {
    if (await call(candidate, "GetMediaPoolItem")) {
      item = candidate;
      break;
    }
  }
  let note = "";
  if (!item) {
    item = await call(ctx.timeline, "GetCurrentVideoItem");
    if (item) note = "Nothing was selected, so this used the clip under the playhead.";
  }
  if (!item) return { ok: false, message: NOTHING };
  const described = await describeItem(item, ctx.timeline);
  if (described.ok && note) described.note = note;
  if (described.ok && described.proxy) {
    described.note = [described.note, "Used the proxy because the original file is offline."]
      .filter(Boolean)
      .join(" ");
  }
  return described;
}

async function playheadStill(resolve, destPath) {
  const ctx = await openProject(resolve);
  if (ctx.error) return { ok: false, message: ctx.error };
  const fpsSetting = await call(ctx.timeline, "GetSetting", "timelineFrameRate");
  const fps = numberOrNull(fpsSetting) || 24;
  const timecode = await call(ctx.timeline, "GetCurrentTimecode");
  const absolute = timecodeToFrame(timecode, fps);
  if (absolute == null) {
    return { ok: false, message: "Resolve didn't report the playhead timecode. Click the timeline and try again." };
  }
  const start = numberOrNull(await call(ctx.timeline, "GetStartFrame")) || 0;
  const offset = Math.max(0, absolute - start);
  let wrote = false;
  const timelineResult = await call(ctx.timeline, "ExportFrame", offset, {
    outputType: "file",
    filePath: destPath,
  });
  if (timelineResult === true || (timelineResult && timelineResult.success)) wrote = true;
  const current = await call(ctx.timeline, "GetCurrentVideoItem");
  if (!wrote && current) {
    const itemStart = numberOrNull(await call(current, "GetStart")) || 0;
    const itemResult = await call(current, "ExportFrame", Math.max(0, absolute - itemStart), {
      outputType: "file",
      filePath: destPath,
    });
    if (itemResult === true || (itemResult && itemResult.success)) wrote = true;
  }
  if (!wrote) {
    return {
      ok: false,
      message:
        "Couldn't grab the playhead frame. Frame export needs DaVinci Resolve Studio 21.1 or newer.",
    };
  }
  const name = String((await call(current, "GetName")) || "Playhead");
  const track = await call(current, "GetTrackTypeAndIndex");
  return {
    ok: true,
    payload: {
      path: destPath,
      label: name,
      clip_name: name,
      clip_id: String((await call(current, "GetUniqueId")) || ""),
      record_frame: absolute,
      track_index: Array.isArray(track) ? numberOrNull(track[1]) : null,
      timeline: String((await call(ctx.timeline, "GetName")) || ""),
      frame_still: true,
    },
  };
}

async function folderNamed(root, name) {
  const subs = asList(await call(root, "GetSubFolderList"));
  for (const folder of subs) {
    const title = String((await call(folder, "GetName")) || "");
    if (title === name) return folder;
  }
  return null;
}

async function sendToResolve(resolve, filePath, destination) {
  const ctx = await openProject(resolve);
  if (ctx.error) return { ok: false, message: ctx.error };
  const pool = await call(ctx.project, "GetMediaPool");
  const root = await call(pool, "GetRootFolder");
  if (!pool || !root) {
    return { ok: false, message: "Couldn't open the Media Pool. Open a project in Resolve and try again." };
  }
  let folder = await folderNamed(root, "AI Generated");
  if (!folder) folder = await call(pool, "AddSubFolder", root, "AI Generated");
  if (!folder) return { ok: false, message: "Resolve didn't create the AI Generated bin." };
  await call(pool, "SetCurrentFolder", folder);
  const imported = asList(await call(pool, "ImportMedia", [filePath]));
  const clip = imported[0];
  if (!clip) return { ok: false, message: `Resolve didn't import ${filePath}.` };
  if (destination !== "timeline") {
    return { ok: true, message: "Sent to the AI Generated bin." };
  }
  const fps = numberOrNull(await call(ctx.timeline, "GetSetting", "timelineFrameRate")) || 24;
  const record = timecodeToFrame(await call(ctx.timeline, "GetCurrentTimecode"), fps);
  const info = { mediaPoolItem: clip, trackIndex: 2, mediaType: 1 };
  if (record != null) info.recordFrame = record;
  let placed = await call(pool, "AppendToTimeline", [info]);
  if (!placed) placed = await call(pool, "AppendToTimeline", [clip]);
  if (!placed) {
    return {
      ok: false,
      message: "The file is in the AI Generated bin, but Resolve didn't place it on the timeline.",
    };
  }
  if (record != null) {
    await call(ctx.timeline, "AddMarker", record, "Blue", "AI Media Studio", "From the Resolve panel", 1, "");
  }
  return { ok: true, message: "Placed on the timeline at the playhead, in the AI Generated bin." };
}

module.exports = {
  NOTHING,
  asList,
  timecodeToFrame,
  fileFromProps,
  hostStatus,
  selectedClip,
  playheadStill,
  sendToResolve,
};
