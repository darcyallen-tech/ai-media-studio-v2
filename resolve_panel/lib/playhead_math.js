"use strict";

function nominalFps(fps) {
  const rate = Number(fps);
  if (!Number.isFinite(rate) || rate <= 1) return 24;
  if (Math.abs(rate - 23.976) < 0.03 || Math.abs(rate - 23.98) < 0.03) return 24;
  if (Math.abs(rate - 29.97) < 0.03) return 30;
  if (Math.abs(rate - 59.94) < 0.03) return 60;
  if (Math.abs(rate - 47.952) < 0.03) return 48;
  return Math.round(rate);
}

function parseFps(value, fallback) {
  if (typeof value === "number" && Number.isFinite(value) && value > 1) return value;
  const match = String(value == null ? "" : value).match(/[0-9]+(?:\.[0-9]+)?/);
  if (!match) return fallback;
  const rate = Number(match[0]);
  return rate > 1 ? rate : fallback;
}

function isDropFrame(timecode) {
  return String(timecode || "").includes(";");
}

function pad2(value) {
  const text = String(Math.max(0, Math.round(Number(value) || 0)));
  return text.length >= 2 ? text : `0${text}`;
}

function framesToTimecode(frames, fps, dropFrame) {
  const whole = Number(frames);
  if (!Number.isFinite(whole) || whole < 0) return "";
  const nominal = nominalFps(fps);
  const ff = Math.round(whole) % nominal;
  const totalSeconds = Math.floor(Math.round(whole) / nominal);
  const ss = totalSeconds % 60;
  const totalMinutes = Math.floor(totalSeconds / 60);
  const mm = totalMinutes % 60;
  const hh = Math.floor(totalMinutes / 60);
  const sep = dropFrame ? ";" : ":";
  return `${pad2(hh)}:${pad2(mm)}:${pad2(ss)}${sep}${pad2(ff)}`;
}

function timecodeToFrames(timecode, fps, dropFrame) {
  const text = String(timecode || "").trim();
  if (!text) return null;
  const drop = dropFrame === true || text.includes(";");
  const parts = text.replace(";", ":").split(":");
  if (parts.length !== 4) return null;
  const nums = parts.map((part) => Number(part));
  if (nums.some((n) => !Number.isFinite(n))) return null;
  const [hours, minutes, seconds, frames] = nums;
  const nominal = nominalFps(fps);
  if (drop && (nominal === 30 || nominal === 60)) {
    const dropped = nominal === 30 ? 2 : 4;
    const totalMinutes = hours * 60 + minutes;
    return (
      nominal * 3600 * hours +
      nominal * 60 * minutes +
      nominal * seconds +
      frames -
      dropped * (totalMinutes - Math.floor(totalMinutes / 10))
    );
  }
  return Math.round((hours * 3600 + minutes * 60 + seconds) * nominal + frames);
}

function playheadRecordFrame(input) {
  const fps = input && input.fps;
  const drop = isDropFrame(input && input.timecode) || isDropFrame(input && input.startTimecode);
  const absolute = timecodeToFrames(input && input.timecode, fps, drop);
  if (absolute == null) return null;
  let origin = null;
  if (input && input.startTimecode) origin = timecodeToFrames(input.startTimecode, fps, drop);
  if (origin == null && input && input.startFrame != null && Number.isFinite(Number(input.startFrame))) {
    origin = Number(input.startFrame);
  }
  if (origin == null) origin = 0;
  return { absolute, relative: absolute - origin, dropFrame: drop };
}

function sourceSample(input) {
  const intoClip = Number(input.playheadFrame) - Number(input.itemStart);
  const timeline = parseFps(input.timelineFps, 24);
  const clip = parseFps(input.clipFps, timeline);
  const scale = clip / timeline;
  const hasLeft = input.leftOffset != null && input.leftOffset !== "" && Number.isFinite(Number(input.leftOffset));
  const base = hasLeft
    ? Number(input.leftOffset)
    : input.sourceStartFrame != null && Number.isFinite(Number(input.sourceStartFrame))
      ? Number(input.sourceStartFrame)
      : 0;
  const sourceFrame = base + intoClip * scale;
  return {
    sourceFrame,
    sourceSeconds: sourceFrame / clip,
    clipFps: clip,
    timelineFps: timeline,
  };
}

function trackOn(value) {
  return !(value === false || value === 0 || value === "0");
}

function clipAtPlayhead(tracks, playheadFrame, playheadAbsolute) {
  const ordered = (tracks || []).slice().sort((a, b) => Number(b.index || 0) - Number(a.index || 0));
  const frames = [];
  if (playheadFrame != null) frames.push(playheadFrame);
  if (playheadAbsolute != null && playheadAbsolute !== playheadFrame) frames.push(playheadAbsolute);
  for (const frame of frames) {
    for (const track of ordered) {
      if (!trackOn(track.enabled)) continue;
      for (const item of track.items || []) {
        if (item.start == null || item.end == null) continue;
        if (Number(item.start) <= frame && frame < Number(item.end)) {
          return { item, frame, trackIndex: track.index };
        }
      }
    }
  }
  return null;
}

module.exports = {
  nominalFps,
  parseFps,
  isDropFrame,
  framesToTimecode,
  timecodeToFrames,
  playheadRecordFrame,
  sourceSample,
  clipAtPlayhead,
};
