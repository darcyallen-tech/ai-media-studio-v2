"use strict";

const fs = require("fs");
const os = require("os");
const path = require("path");
const math = require("./playhead_math");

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

async function describeItem(item, timeline, project) {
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
      project: String((await call(project, "GetName")) || ""),
      frame_still: false,
    },
  };
}

async function findTimelineItem(timeline, options) {
  const allowEmptyPath = !!(options && options.allowEmptyPath);
  const selected = asList(await call(timeline, "GetSelectedClips"));
  let item = null;
  for (const candidate of selected) {
    if (allowEmptyPath || (await call(candidate, "GetMediaPoolItem"))) {
      item = candidate;
      break;
    }
  }
  let note = "";
  if (!item) {
    item = await call(timeline, "GetCurrentVideoItem");
    if (item) note = "Nothing was selected, so this used the clip under the playhead.";
  }
  return { item, note };
}

async function selectedClip(resolve) {
  const ctx = await openProject(resolve);
  if (ctx.error) return { ok: false, message: ctx.error };
  const found = await findTimelineItem(ctx.timeline);
  if (!found.item) return { ok: false, message: NOTHING };
  const described = await describeItem(found.item, ctx.timeline, ctx.project);
  if (described.ok && found.note) described.note = found.note;
  if (described.ok && described.proxy) {
    described.note = [described.note, "Used the proxy because the original file is offline."]
      .filter(Boolean)
      .join(" ");
  }
  return described;
}

async function readVideoTracks(timeline) {
  const count = numberOrNull(await call(timeline, "GetTrackCount", "video")) || 0;
  const tracks = [];
  for (let index = 1; index <= count; index += 1) {
    const enabled = await call(timeline, "GetIsTrackEnabled", "video", index);
    const rawItems = asList(await call(timeline, "GetItemListInTrack", "video", index));
    const items = [];
    for (const item of rawItems) {
      const pool = await call(item, "GetMediaPoolItem");
      const props = await clipProps(pool);
      const file = fileFromProps(props);
      items.push({
        start: numberOrNull(await call(item, "GetStart")),
        end: numberOrNull(await call(item, "GetEnd")),
        leftOffset: numberOrNull(await call(item, "GetLeftOffset")),
        sourceStartFrame: numberOrNull(await call(item, "GetSourceStartFrame")),
        clipFps: math.parseFps(props.FPS, null),
        name: String((await call(item, "GetName")) || ""),
        clipId: String((await call(item, "GetUniqueId")) || ""),
        path: file ? file.path : "",
        proxy: !!(file && file.proxy),
      });
    }
    tracks.push({ index, enabled: !(enabled === false || enabled === 0 || enabled === "0"), items });
  }
  return tracks;
}

function fileReady(filePath) {
  try {
    const stat = fs.statSync(filePath);
    return stat.isFile() && stat.size > 0;
  } catch (err) {
    return false;
  }
}

function tempStillPath() {
  return path.join(os.tmpdir(), `aims-frame-${Date.now()}-${Math.random().toString(16).slice(2)}.png`);
}

async function tryExportFrame(timeline, offset, dest) {
  if (!timeline || typeof timeline.ExportFrame !== "function") return false;
  try {
    const result = await asPromise(
      timeline.ExportFrame(offset, { outputType: "file", filePath: dest }),
    );
    const success = result && typeof result === "object" ? !!result.success : !!result;
    if (success && fileReady(dest)) return true;
  } catch (err) {
    // Fall through to the next export method.
  }
  try {
    fs.unlinkSync(dest);
  } catch (err) {
    // The failed export may not have written a file.
  }
  return false;
}

async function tryExportStill(project, dest) {
  if (!project || typeof project.ExportCurrentFrameAsStill !== "function") return false;
  try {
    const result = await asPromise(project.ExportCurrentFrameAsStill(dest));
    if (result !== false && fileReady(dest)) return true;
  } catch (err) {
    // Fall through to the ungraded source-file pull.
  }
  try {
    fs.unlinkSync(dest);
  } catch (err) {
    // The failed still export may not have written a file.
  }
  return false;
}

async function playheadStill(resolve) {
  const ctx = await openProject(resolve);
  if (ctx.error) return { ok: false, message: ctx.error };
  const fps = math.parseFps(await call(ctx.timeline, "GetSetting", "timelineFrameRate"), 24);
  const timecode = String((await call(ctx.timeline, "GetCurrentTimecode")) || "");
  const startTimecode = String((await call(ctx.timeline, "GetStartTimecode")) || "");
  const startFrame = numberOrNull(await call(ctx.timeline, "GetStartFrame"));
  const where = math.playheadRecordFrame({
    timecode,
    startTimecode,
    startFrame,
    fps,
  });
  if (!where || !timecode) {
    return { ok: false, message: "Resolve didn't report the playhead timecode. Click the timeline and try again." };
  }
  const tracks = await readVideoTracks(ctx.timeline);
  const hit = math.clipAtPlayhead(tracks, where.relative, where.absolute);
  const dest = tempStillPath();
  const frameOffset = Math.max(0, where.absolute - (startFrame == null ? 0 : startFrame));
  let gradedPath = "";
  if (await tryExportFrame(ctx.timeline, frameOffset, dest)) gradedPath = dest;
  else if (await tryExportStill(ctx.project, dest)) gradedPath = dest;
  if (gradedPath) {
    return {
      ok: true,
      graded: true,
      tempPath: gradedPath,
      payload: {
        path: gradedPath,
        label: (hit && hit.item && hit.item.name) || "Playhead",
        clip_name: (hit && hit.item && hit.item.name) || "Playhead",
        clip_id: (hit && hit.item && hit.item.clipId) || "",
        record_frame: where.absolute,
        track_index: hit ? hit.trackIndex : null,
        timeline: String((await call(ctx.timeline, "GetName")) || ""),
        project: String((await call(ctx.project, "GetName")) || ""),
        frame_still: true,
        timecode,
        fps,
      },
      note: `Playhead ${timecode}. Graded composite frame.`,
    };
  }
  if (!hit || !hit.item || !hit.item.path) {
    return {
      ok: false,
      message: "There's no video clip under the playhead. Park the playhead on a clip, then try again.",
    };
  }
  const sample = math.sourceSample({
    leftOffset: hit.item.leftOffset,
    sourceStartFrame: hit.item.sourceStartFrame,
    playheadFrame: hit.frame,
    itemStart: hit.item.start,
    timelineFps: fps,
    clipFps: hit.item.clipFps,
  });
  return {
    ok: true,
    graded: false,
    payload: {
      path: hit.item.path,
      label: hit.item.name || "Playhead",
      clip_name: hit.item.name || "Playhead",
      clip_id: hit.item.clipId || "",
      record_frame: where.absolute,
      track_index: hit.trackIndex,
      timeline: String((await call(ctx.timeline, "GetName")) || ""),
      project: String((await call(ctx.project, "GetName")) || ""),
      frame_still: true,
      source_seconds: sample.sourceSeconds,
      timecode,
      fps: sample.clipFps,
    },
    note: `Playhead ${timecode}. Used the ungraded source file because Resolve couldn't export the graded frame.`,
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

function kindFromPath(filePath, hinted) {
  const hint = String(hinted || "").toLowerCase();
  if (hint === "audio" || hint === "video" || hint === "image" || hint === "svg") return hint === "svg" ? "image" : hint;
  const ext = path.extname(String(filePath || "")).toLowerCase().replace(".", "");
  if (["wav", "mp3", "m4a", "aac", "flac", "ogg"].indexOf(ext) >= 0) return "audio";
  if (["png", "jpg", "jpeg", "webp", "gif", "bmp", "tif", "tiff", "svg"].indexOf(ext) >= 0) return "image";
  return "video";
}

function trackLocked(value) {
  return value === true || value === 1 || value === "1";
}

function itemOverlaps(item, frame) {
  if (frame == null || item.start == null || item.end == null) return false;
  return Number(item.start) <= frame && frame < Number(item.end);
}

async function readPlacementTracks(timeline, kind) {
  const trackType = kind === "audio" ? "audio" : "video";
  const count = numberOrNull(await call(timeline, "GetTrackCount", trackType)) || 0;
  const tracks = [];
  for (let index = 1; index <= count; index += 1) {
    const locked = trackLocked(await call(timeline, "GetIsTrackLocked", trackType, index));
    const enabled = await call(timeline, "GetIsTrackEnabled", trackType, index);
    const rawItems = asList(await call(timeline, "GetItemListInTrack", trackType, index));
    const items = [];
    for (const item of rawItems) {
      items.push({
        start: numberOrNull(await call(item, "GetStart")),
        end: numberOrNull(await call(item, "GetEnd")),
      });
    }
    tracks.push({
      index,
      locked,
      enabled: !(enabled === false || enabled === 0 || enabled === "0"),
      items,
    });
  }
  return tracks;
}

function pickPlacementTrack(kind, tracks, playhead) {
  const rows = (tracks || []).filter((row) => !row.locked);
  const free = (row) => !(row.items || []).some((item) => itemOverlaps(item, playhead));
  if (kind === "audio") {
    const open = rows.find(free);
    return (open || rows[0] || { index: 1 }).index;
  }
  const above = rows.filter((row) => row.index >= 2);
  const openAbove = above.find(free);
  if (openAbove) return openAbove.index;
  const openAny = rows.find(free);
  if (openAny) return openAny.index;
  return (rows[0] || { index: 2 }).index;
}

async function playheadFrame(timeline) {
  const fps = math.parseFps(await call(timeline, "GetSetting", "timelineFrameRate"), 24);
  const where = math.playheadRecordFrame({
    timecode: String((await call(timeline, "GetCurrentTimecode")) || ""),
    startTimecode: String((await call(timeline, "GetStartTimecode")) || ""),
    startFrame: numberOrNull(await call(timeline, "GetStartFrame")),
    fps,
  });
  if (where) return where.absolute;
  return timecodeToFrame(await call(timeline, "GetCurrentTimecode"), fps);
}

async function sendToResolve(resolve, filePath, destination, mediaKind) {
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
  const kind = kindFromPath(filePath, mediaKind);
  const record = await playheadFrame(ctx.timeline);
  const tracks = await readPlacementTracks(ctx.timeline, kind);
  const trackIndex = pickPlacementTrack(kind, tracks, record);
  const mediaType = kind === "audio" ? 2 : 1;
  const info = { mediaPoolItem: clip, trackIndex, mediaType };
  if (record != null) info.recordFrame = record;
  let placed = await call(pool, "AppendToTimeline", [info]);
  if (!placed && record != null) {
    placed = await call(pool, "AppendToTimeline", [{ mediaPoolItem: clip, trackIndex, mediaType }]);
  }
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
  const trackLabel = kind === "audio" ? `A${trackIndex}` : `V${trackIndex}`;
  const timelineName = String((await call(ctx.timeline, "GetName")) || "");
  const projectName = String((await call(ctx.project, "GetName")) || "");
  return {
    ok: true,
    message: `Placed on ${trackLabel} at the playhead, in the AI Generated bin.`,
    trackIndex,
    mediaType,
    timeline: timelineName,
    project: projectName,
  };
}

function mapEntries(value) {
  if (!value || typeof value !== "object") return [];
  return Object.keys(value).map((key) => ({ key, value: value[key] }));
}

function looksLike(text, needles) {
  const hay = String(text || "").toLowerCase();
  return needles.some((needle) => hay.indexOf(needle) >= 0);
}

function pickRenderFormat(formats) {
  const rows = mapEntries(formats);
  const mp4 = rows.find((row) => looksLike(row.key, ["mp4"]) || looksLike(row.value, ["mp4", "mpeg-4"]));
  if (mp4) return mp4;
  const mov = rows.find((row) => looksLike(row.key, ["mov", "quicktime"]) || looksLike(row.value, ["mov", "quicktime"]));
  if (mov) return mov;
  return rows[0] || null;
}

function pickRenderCodec(codecs) {
  const rows = mapEntries(codecs);
  const h264 = rows.find(
    (row) => looksLike(row.key, ["h.264", "h264", "avc"]) || looksLike(row.value, ["h.264", "h264", "avc"]),
  );
  return h264 || rows[0] || null;
}

function formatArg(choice) {
  if (!choice) return "";
  if (looksLike(choice.key, ["mp4", "mov", "avi", "mkv"])) return choice.key;
  if (looksLike(choice.value, ["mp4", "mov", "avi", "mkv"])) return String(choice.value);
  return choice.key;
}

function codecArg(choice) {
  if (!choice) return "";
  return choice.key || String(choice.value || "");
}

async function clipRange(item) {
  const start = numberOrNull(await call(item, "GetStart"));
  const end = numberOrNull(await call(item, "GetEnd"));
  const duration = numberOrNull(await call(item, "GetDuration"));
  if (start == null) return null;
  let inclusiveEnd = null;
  if (end != null && end > start) inclusiveEnd = end - 1;
  else if (duration != null && duration > 0) inclusiveEnd = start + duration - 1;
  if (inclusiveEnd == null || inclusiveEnd < start) return null;
  return { start, endInclusive: inclusiveEnd };
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function renderStatusName(status) {
  if (!status) return "";
  if (typeof status === "string") return status;
  return String(status.JobStatus || status.jobStatus || status.Status || "");
}

function renderPercent(status) {
  if (!status || typeof status !== "object") return null;
  const raw = status.CompletionPercentage != null ? status.CompletionPercentage : status.completionPercentage;
  const number = Number(raw);
  return Number.isFinite(number) ? number : null;
}

function findRenderedFile(dir, customName) {
  let names = [];
  try {
    names = fs.readdirSync(dir);
  } catch (err) {
    return "";
  }
  const hit = names.find((name) => name === customName || name.indexOf(customName) === 0);
  return hit ? path.join(dir, hit) : "";
}

async function gradedClip(resolve, options) {
  const opts = options || {};
  const ctx = await openProject(resolve);
  if (ctx.error) return { ok: false, message: ctx.error };
  const found = await findTimelineItem(ctx.timeline, { allowEmptyPath: true });
  if (!found.item) return { ok: false, message: NOTHING };
  const range = await clipRange(found.item);
  if (!range) {
    return { ok: false, message: "Resolve didn't report the clip in and out points." };
  }
  const name = String((await call(found.item, "GetName")) || "").trim() || "clip";
  const track = await call(found.item, "GetTrackTypeAndIndex");
  const trackIndex = Array.isArray(track) ? numberOrNull(track[1]) : null;
  const stamp = Date.now();
  const backupName = `__aims_temp_backup_${stamp}`;
  const customName = `aims_graded_${stamp}`;
  const tempDir = fs.mkdtempSync(path.join(os.tmpdir(), "aims-graded-"));
  let jobId = null;
  let savedFormat = null;
  let savedMode = null;
  let savedPage = null;
  let keepTemp = false;
  const calls = [];
  const noteCall = (label) => calls.push(label);

  try {
    savedPage = await call(resolve, "GetCurrentPage");
    savedFormat = await call(ctx.project, "GetCurrentRenderFormatAndCodec");
    savedMode = await call(ctx.project, "GetCurrentRenderMode");
    await call(ctx.project, "SaveAsNewRenderPreset", backupName);
    noteCall("SaveAsNewRenderPreset");

    const formats = await call(ctx.project, "GetRenderFormats");
    const formatChoice = pickRenderFormat(formats);
    if (!formatChoice) {
      return { ok: false, message: "Resolve didn't list a render format." };
    }
    const format = formatArg(formatChoice);
    const codecs = await call(ctx.project, "GetRenderCodecs", format);
    const codecChoice = pickRenderCodec(codecs);
    if (!codecChoice) {
      return { ok: false, message: `Resolve didn't list a codec for ${format}.` };
    }
    const codec = codecArg(codecChoice);
    await call(resolve, "OpenPage", "deliver");
    await call(ctx.project, "SetCurrentRenderFormatAndCodec", format, codec);
    await call(ctx.project, "SetCurrentRenderMode", 1);
    const configured = await call(ctx.project, "SetRenderSettings", {
      SelectAllFrames: false,
      MarkIn: range.start,
      MarkOut: range.endInclusive,
      TargetDir: tempDir,
      CustomName: customName,
      ExportVideo: true,
      ExportAudio: true,
    });
    if (configured === false) {
      return { ok: false, message: "Resolve didn't accept the graded clip render settings." };
    }
    jobId = await call(ctx.project, "AddRenderJob");
    if (!jobId) return { ok: false, message: "Resolve didn't add a render job for the graded clip." };
    noteCall("AddRenderJob");
    let started = await call(ctx.project, "StartRendering", jobId);
    if (started === false || started == null) started = await call(ctx.project, "StartRendering", [jobId]);
    if (started === false) return { ok: false, message: "Resolve didn't start rendering the graded clip." };

    const timeoutMs = opts.timeoutMs || 30 * 60 * 1000;
    const startedAt = Date.now();
    while (Date.now() - startedAt < timeoutMs) {
      if (opts.shouldCancel && opts.shouldCancel()) {
        await call(ctx.project, "StopRendering");
        return { ok: false, cancelled: true, message: "Stopped the graded clip render." };
      }
      const status = await call(ctx.project, "GetRenderJobStatus", jobId);
      const state = renderStatusName(status).toLowerCase();
      const percent = renderPercent(status);
      if (opts.onProgress) {
        opts.onProgress({
          percent,
          status: renderStatusName(status),
          message:
            percent != null
              ? `Rendering graded clip… ${Math.round(percent)}%`
              : "Rendering graded clip…",
        });
      }
      if (state === "complete" || state === "completed") break;
      if (state === "failed" || state === "cancelled" || state === "canceled") {
        return { ok: false, message: `The graded clip render ${state}.` };
      }
      const rendering = await call(ctx.project, "IsRenderingInProgress");
      if (rendering === false && findRenderedFile(tempDir, customName)) break;
      await sleep(opts.pollMs || 400);
    }

    const rendered = findRenderedFile(tempDir, customName);
    if (!rendered || !fileReady(rendered)) {
      return { ok: false, message: "Resolve finished, but the graded clip file wasn't found." };
    }
    keepTemp = true;
    return {
      ok: true,
      graded: true,
      tempPath: rendered,
      tempDir,
      note: [found.note, "Pulled the graded clip from the timeline."].filter(Boolean).join(" "),
      payload: {
        path: rendered,
        label: name,
        clip_name: name,
        clip_id: String((await call(found.item, "GetUniqueId")) || ""),
        record_frame: range.start,
        track_index: trackIndex,
        timeline: String((await call(ctx.timeline, "GetName")) || ""),
        project: String((await call(ctx.project, "GetName")) || ""),
        frame_still: false,
      },
      calls,
    };
  } finally {
    await call(ctx.project, "LoadRenderPreset", backupName);
    noteCall("LoadRenderPreset");
    if (savedFormat && typeof savedFormat === "object") {
      const format = savedFormat.format || savedFormat.Format;
      const codec = savedFormat.codec || savedFormat.Codec;
      if (format && codec) await call(ctx.project, "SetCurrentRenderFormatAndCodec", format, codec);
    }
    if (savedMode != null) await call(ctx.project, "SetCurrentRenderMode", savedMode);
    if (savedPage) await call(resolve, "OpenPage", savedPage);
    if (jobId) {
      await call(ctx.project, "DeleteRenderJob", jobId);
      noteCall("DeleteRenderJob");
    }
    await call(ctx.project, "DeleteRenderPreset", backupName);
    noteCall("DeleteRenderPreset");
    if (!keepTemp) cleanupTemp(tempDir);
  }
}

function cleanupTemp(target) {
  if (!target) return;
  try {
    const stat = fs.statSync(target);
    if (stat.isDirectory()) fs.rmSync(target, { recursive: true, force: true });
    else fs.unlinkSync(target);
  } catch (err) {
    // Temp cleanup is best-effort.
  }
}

module.exports = {
  NOTHING,
  asList,
  timecodeToFrame,
  fileFromProps,
  hostStatus,
  selectedClip,
  playheadStill,
  gradedClip,
  sendToResolve,
  pickPlacementTrack,
  pickRenderFormat,
  pickRenderCodec,
  kindFromPath,
  cleanupTemp,
};
