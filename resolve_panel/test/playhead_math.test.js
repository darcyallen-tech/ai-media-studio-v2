"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const math = require("../lib/playhead_math");

test("playhead past a timeline that starts at one hour is not the clip's first frame", () => {
  const where = math.playheadRecordFrame({
    timecode: "01:00:33:01",
    startTimecode: "01:00:00:00",
    fps: 24,
  });
  assert.equal(where.relative, 33 * 24 + 1);
  assert.equal(where.absolute, 3600 * 24 + 33 * 24 + 1);

  const clipStart = 29 * 24;
  const sample = math.sourceSample({
    leftOffset: 0,
    playheadFrame: where.relative,
    itemStart: clipStart,
    timelineFps: 24,
    clipFps: 24,
  });
  assert.equal(sample.sourceFrame, 97);
  assert.ok(Math.abs(sample.sourceSeconds - 97 / 24) < 1e-9);
  assert.notEqual(sample.sourceFrame, 0);
});

test("a trimmed clip adds the left offset to the playhead delta", () => {
  const sample = math.sourceSample({
    leftOffset: 48,
    sourceStartFrame: 0,
    playheadFrame: 33 * 24 + 1,
    itemStart: 29 * 24,
    timelineFps: 24,
    clipFps: 24,
  });
  assert.equal(sample.sourceFrame, 48 + 97);
  assert.ok(Math.abs(sample.sourceSeconds - 145 / 24) < 1e-9);
});

test("clip fps different from the timeline scales the source frame", () => {
  const sample = math.sourceSample({
    leftOffset: 0,
    playheadFrame: 33 * 24 + 1,
    itemStart: 29 * 24,
    timelineFps: 24,
    clipFps: 30,
  });
  assert.ok(Math.abs(sample.sourceFrame - 97 * (30 / 24)) < 1e-9);
  assert.ok(Math.abs(sample.sourceSeconds - 97 / 24) < 1e-9);
});

test("drop-frame timecode drops two frames at the minute, except every tenth", () => {
  const start = math.timecodeToFrames("01:00:00;00", 29.97, true);
  const playhead = math.timecodeToFrames("01:01:00;02", 29.97, true);
  const nondrop = math.timecodeToFrames("01:01:00:02", 30, false) - math.timecodeToFrames("01:00:00:00", 30, false);
  assert.equal(playhead - start, nondrop - 2);
});

test("the top enabled video track wins when two clips cover the playhead", () => {
  const tracks = [
    {
      index: 1,
      enabled: true,
      items: [{ start: 696, end: 900, name: "V1" }],
    },
    {
      index: 2,
      enabled: true,
      items: [{ start: 700, end: 800, name: "V2" }],
    },
    {
      index: 3,
      enabled: false,
      items: [{ start: 0, end: 5000, name: "V3" }],
    },
  ];
  const hit = math.clipAtPlayhead(tracks, 793, 87193);
  assert.equal(hit.item.name, "V2");
  assert.equal(hit.trackIndex, 2);
});
