"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const layout = require("../lib/layout");
const slots = require("../lib/slots");
const bridge = require("../lib/resolve_bridge");

const root = path.join(__dirname, "..");

function writeStill(filePath) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, Buffer.from("89504e470d0a1a0a", "hex"));
}

test("minimized window chrome is transparent and compact around the AI pill", () => {
  const chrome = layout.windowChrome();
  assert.equal(chrome.transparent, true);
  assert.equal(chrome.backgroundColor, "#00000000");
  assert.equal(chrome.hasShadow, false);
  const main = fs.readFileSync(path.join(root, "main.js"), "utf8");
  const css = fs.readFileSync(path.join(root, "panel.css"), "utf8");
  assert.match(main, /transparent: true/);
  assert.match(main, /backgroundColor: "#00000000"/);
  assert.match(main, /hasShadow: false/);
  assert.match(css, /html, body \{[\s\S]*background: transparent/);
  assert.match(css, /#shell \{[\s\S]*background: var\(--bg\)/);

  const area = { x: 0, y: 0, width: 1920, height: 1080 };
  const idle = layout.defaultBounds("min", area);
  assert.equal(idle.width, 80);
  assert.equal(idle.height, 80);
  assert.ok(idle.width < 120 && idle.height < 120);
  const hover = layout.hoverBounds(idle, area);
  assert.ok(hover.width > idle.width);
  assert.ok(hover.height > idle.height);
  assert.equal(hover.x + hover.width, idle.x + idle.width);
  assert.equal(hover.y + hover.height, idle.y + idle.height);
  assert.equal(layout.shapeOk("min", idle, area), true);
  assert.equal(layout.shapeOk("min", { x: 0, y: 0, width: 340, height: 260 }, area), false);
});

test("restore uses the saved restoreLayout instead of always opening the bottom bar", () => {
  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  const main = fs.readFileSync(path.join(root, "main.js"), "utf8");
  assert.match(renderer, /applyLayout\(\(result && result\.layout\) \|\| "horizontal"\)/);
  assert.doesNotMatch(renderer, /aims\.restore\(\);\s*applyLayout\("horizontal"\)/);
  assert.match(main, /placeWindow\(windowState\.restoreLayout \|\| "horizontal"\)/);
});

test("horizontal defaults are a slim bar and old tall saves migrate once", () => {
  const area = { x: 0, y: 0, width: 2560, height: 1440 };
  const wide = layout.defaultBounds("horizontal", area);
  assert.ok(wide.height >= 270 && wide.height <= 320);
  assert.ok(wide.height < Math.round(area.height * 0.46));
  assert.equal(layout.HORIZONTAL_MIN_HEIGHT, 240);
  const main = fs.readFileSync(path.join(root, "main.js"), "utf8");
  assert.match(main, /HORIZONTAL_MIN_HEIGHT|minSizeFor/);

  const migrated = layout.migrateWindowState({
    layoutVersion: 1,
    bounds: { horizontal: { x: 12, y: 800, width: 2500, height: 500 } },
  });
  assert.equal(migrated.layoutVersion, 2);
  assert.equal(migrated.bounds.horizontal, undefined);

  const kept = layout.migrateWindowState({
    layoutVersion: 2,
    bounds: { horizontal: { x: 12, y: 1100, width: 2500, height: 300 } },
  });
  assert.equal(kept.bounds.horizontal.height, 300);

  const again = layout.migrateWindowState({
    layoutVersion: 1,
    bounds: { horizontal: { x: 12, y: 1100, width: 2500, height: 300 } },
  });
  assert.equal(again.bounds.horizontal.height, 300);
});

test("progressive slots keep Start plus one empty ref, and paste lands in the first image slot", () => {
  const model = {
    id: "vision:wan",
    supports_end_frame: true,
    required_slots: ["start_still"],
    optional_slots: ["end_still", "ref_images"],
    size_limits: { max_ref_images: 7 },
  };
  const plan = slots.slotPlan("video", model, "music");
  assert.ok(plan.filter((row) => row.role === "ref_images").length >= 7);
  let state = slots.emptySlots();
  const emptyVisible = slots.visiblePlan(plan, state).map((row) => row.label);
  assert.deepEqual(emptyVisible, ["Start", "End", "Ref 1"]);

  const pasted = slots.pasteIntoSlots(state, plan, { path: "paste.png", kind: "image", name: "paste" });
  assert.equal(pasted.placed, true);
  assert.equal(pasted.slots.start_still.path, "paste.png");
  assert.equal(slots.itemStored(pasted.slots, { path: "paste.png" }), true);

  const second = slots.pasteIntoSlots(pasted.slots, plan, { path: "end.png", kind: "image" });
  assert.equal(second.placed, true);
  assert.equal(second.slots.end_still.path, "end.png");
  const filledVisible = slots.visiblePlan(plan, second.slots).map((row) => row.label);
  assert.deepEqual(filledVisible, ["Start", "End", "Ref 1"]);

  const withRef = slots.placeItem(second.slots, plan, { path: "ref.png", kind: "image" }, plan.find((row) => row.label === "Ref 1"));
  assert.deepEqual(
    slots.visiblePlan(plan, withRef).map((row) => row.label),
    ["Start", "End", "Ref 1", "Ref 2"],
  );

  const extend = slots.slotPlan("extend", { required_slots: ["source_video"] }, "music");
  const blocked = slots.pasteIntoSlots(slots.emptySlots(), extend, { path: "paste.png", kind: "image" });
  assert.equal(blocked.placed, false);
  assert.match(blocked.reason, /no image slot/);
  assert.equal(slots.itemStored(blocked.slots, { path: "paste.png" }), false);

  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  assert.match(renderer, /pasteIntoSlots/);
  assert.match(renderer, /placed\.placed \? "Pasted an image into the source slots\."/);
});

test("playhead frame prefers Timeline.ExportFrame, then ExportCurrentFrameAsStill, then ungraded ffmpeg", async () => {
  const destWrites = [];
  const timeline = {
    GetName: () => "Timeline 1",
    GetSetting: () => "24",
    GetCurrentTimecode: () => "01:00:12:08",
    GetStartTimecode: () => "01:00:00:00",
    GetStartFrame: () => 86400,
    GetTrackCount: () => 1,
    GetIsTrackEnabled: () => true,
    GetItemListInTrack: () => [
      {
        GetStart: () => 86400,
        GetEnd: () => 87000,
        GetLeftOffset: () => 0,
        GetSourceStartFrame: () => 0,
        GetName: () => "Kitchen",
        GetUniqueId: () => "abc",
        GetMediaPoolItem: () => ({
          GetClipProperty: () => ({ "File Path": "C:\\clips\\kitchen.mov", FPS: "24", Frames: "200" }),
        }),
      },
    ],
    ExportFrame: (offset, options) => {
      destWrites.push(["timeline", offset, options.filePath]);
      writeStill(options.filePath);
      return { success: true };
    },
  };
  const project = {
    GetName: () => "Open House",
    GetCurrentTimeline: () => timeline,
    ExportCurrentFrameAsStill: (filePath) => {
      destWrites.push(["still", filePath]);
      writeStill(filePath);
      return true;
    },
  };
  const resolve = {
    GetProjectManager: () => ({ GetCurrentProject: () => project }),
  };

  const graded = await bridge.playheadStill(resolve);
  assert.equal(graded.ok, true);
  assert.equal(graded.graded, true);
  assert.equal(graded.payload.frame_still, true);
  assert.equal(graded.payload.source_seconds, undefined);
  assert.ok(fs.existsSync(graded.payload.path));
  assert.equal(destWrites[0][0], "timeline");
  assert.equal(destWrites[0][1], 12 * 24 + 8);
  bridge.cleanupTemp(graded.tempPath);

  timeline.ExportFrame = () => ({ success: false });
  const still = await bridge.playheadStill(resolve);
  assert.equal(still.ok, true);
  assert.equal(still.graded, true);
  assert.equal(destWrites[destWrites.length - 1][0], "still");
  bridge.cleanupTemp(still.tempPath);

  project.ExportCurrentFrameAsStill = () => false;
  const ungraded = await bridge.playheadStill(resolve);
  assert.equal(ungraded.ok, true);
  assert.equal(ungraded.graded, false);
  assert.equal(ungraded.payload.path, "C:\\clips\\kitchen.mov");
  assert.ok(ungraded.payload.source_seconds != null);
  assert.match(ungraded.note, /ungraded/);
});

test("graded clip render backs up Deliver settings, never deletes every job, and restores in finally", async () => {
  const calls = [];
  let renderedPath = "";
  const item = {
    GetName: () => "Compound",
    GetUniqueId: () => "cmp",
    GetStart: () => 100,
    GetEnd: () => 148,
    GetDuration: () => 48,
    GetTrackTypeAndIndex: () => ["video", 1],
    GetMediaPoolItem: () => null,
  };
  const project = {
    GetName: () => "Open House",
    GetCurrentTimeline: () => ({
      GetName: () => "Timeline 1",
      GetSelectedClips: () => [item],
      GetCurrentVideoItem: () => item,
    }),
    SaveAsNewRenderPreset: (name) => {
      calls.push(["SaveAsNewRenderPreset", name]);
      return true;
    },
    GetCurrentRenderFormatAndCodec: () => ({ format: "mov", codec: "DNxHR" }),
    GetCurrentRenderMode: () => 0,
    GetRenderFormats: () => ({ mp4: "MP4", mov: "QuickTime" }),
    GetRenderCodecs: (format) => {
      calls.push(["GetRenderCodecs", format]);
      return { "H.264": "H264", "H.265": "H265" };
    },
    SetCurrentRenderFormatAndCodec: (format, codec) => {
      calls.push(["SetCurrentRenderFormatAndCodec", format, codec]);
      return true;
    },
    SetCurrentRenderMode: (mode) => {
      calls.push(["SetCurrentRenderMode", mode]);
      return true;
    },
    SetRenderSettings: (settings) => {
      calls.push(["SetRenderSettings", settings.MarkIn, settings.MarkOut, settings.SelectAllFrames]);
      renderedPath = path.join(settings.TargetDir, `${settings.CustomName}.mp4`);
      return true;
    },
    AddRenderJob: () => {
      calls.push(["AddRenderJob"]);
      return "job-aims";
    },
    StartRendering: (jobId) => {
      calls.push(["StartRendering", jobId]);
      fs.writeFileSync(renderedPath, Buffer.from("mp4"));
      return true;
    },
    GetRenderJobStatus: () => ({ JobStatus: "Complete", CompletionPercentage: 100 }),
    IsRenderingInProgress: () => false,
    LoadRenderPreset: (name) => {
      calls.push(["LoadRenderPreset", name]);
      return true;
    },
    DeleteRenderJob: (jobId) => {
      calls.push(["DeleteRenderJob", jobId]);
      return true;
    },
    DeleteAllRenderJobs: () => {
      calls.push(["DeleteAllRenderJobs"]);
      return true;
    },
    DeleteRenderPreset: (name) => {
      calls.push(["DeleteRenderPreset", name]);
      return true;
    },
  };
  const resolve = {
    GetCurrentPage: () => "edit",
    OpenPage: (page) => {
      calls.push(["OpenPage", page]);
      return true;
    },
    GetProjectManager: () => ({ GetCurrentProject: () => project }),
  };

  const read = await bridge.gradedClip(resolve, { pollMs: 10, timeoutMs: 1000 });
  assert.equal(read.ok, true);
  assert.equal(read.payload.clip_name, "Compound");
  assert.ok(fs.existsSync(read.tempPath));
  assert.deepEqual(
    calls.find((row) => row[0] === "SetRenderSettings"),
    ["SetRenderSettings", 100, 147, false],
  );
  assert.equal(calls.some((row) => row[0] === "DeleteAllRenderJobs"), false);
  assert.equal(calls.some((row) => row[0] === "DeleteRenderJob" && row[1] === "job-aims"), true);
  assert.equal(calls.some((row) => row[0] === "LoadRenderPreset"), true);
  assert.equal(calls.some((row) => row[0] === "DeleteRenderPreset"), true);
  assert.equal(calls.some((row) => row[0] === "OpenPage" && row[1] === "edit"), true);
  const src = fs.readFileSync(path.join(root, "lib", "resolve_bridge.js"), "utf8");
  assert.doesNotMatch(src, /DeleteAllRenderJobs/);
  bridge.cleanupTemp(read.tempDir);
});

test("To Timeline places audio on a free audio track and picture on V2 when it is free", async () => {
  assert.equal(
    bridge.pickPlacementTrack(
      "audio",
      [
        { index: 1, locked: false, items: [{ start: 0, end: 50 }] },
        { index: 2, locked: false, items: [] },
      ],
      10,
    ),
    2,
  );
  assert.equal(
    bridge.pickPlacementTrack(
      "video",
      [
        { index: 1, locked: false, items: [] },
        { index: 2, locked: false, items: [{ start: 0, end: 40 }] },
        { index: 3, locked: false, items: [] },
      ],
      10,
    ),
    3,
  );
  assert.equal(
    bridge.pickPlacementTrack(
      "image",
      [
        { index: 1, locked: false, items: [{ start: 0, end: 40 }] },
        { index: 2, locked: true, items: [] },
      ],
      10,
    ),
    1,
  );

  const calls = [];
  const folder = { GetName: () => "Master", GetSubFolderList: () => [] };
  const resolve = {
    GetProjectManager: () => ({
      GetCurrentProject: () => ({
        GetName: () => "Open House",
        GetMediaPool: () => ({
          GetRootFolder: () => folder,
          AddSubFolder: (rootFolder, name) => {
            calls.push(["bin", name]);
            return { GetName: () => name };
          },
          SetCurrentFolder: () => true,
          ImportMedia: (paths) => {
            calls.push(["import", paths[0]]);
            return [{ name: path.basename(paths[0]) }];
          },
          AppendToTimeline: (rows) => {
            calls.push(["timeline", rows[0].trackIndex, rows[0].mediaType, rows[0].recordFrame]);
            return true;
          },
        }),
        GetCurrentTimeline: () => ({
          GetName: () => "Timeline 1",
          GetCurrentTimecode: () => "01:00:12:08",
          GetStartTimecode: () => "01:00:00:00",
          GetStartFrame: () => 86400,
          GetSetting: () => "24",
          GetTrackCount: (kind) => (kind === "audio" ? 2 : 2),
          GetIsTrackLocked: () => false,
          GetIsTrackEnabled: () => true,
          GetItemListInTrack: (kind, index) => {
            if (kind === "video" && index === 2) return [];
            if (kind === "audio" && index === 1) {
              return [{ GetStart: () => 0, GetEnd: () => 90000 }];
            }
            return [];
          },
          AddMarker: () => true,
        }),
      }),
    }),
  };

  const audio = await bridge.sendToResolve(resolve, "C:\\out\\sfx.wav", "timeline", "audio");
  assert.equal(audio.ok, true);
  assert.equal(audio.mediaType, 2);
  assert.equal(audio.trackIndex, 2);
  const picture = await bridge.sendToResolve(resolve, "C:\\out\\shot.png", "timeline", "image");
  assert.equal(picture.ok, true);
  assert.equal(picture.mediaType, 1);
  assert.equal(picture.trackIndex, 2);
});

test("horizontal CSS rebalances columns and the preview overlay is in the panel shell", () => {
  const css = fs.readFileSync(path.join(root, "panel.css"), "utf8");
  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  assert.match(css, /clamp\(320px, 28%, 440px\)/);
  assert.match(css, /clamp\(360px, 32%, 520px\)/);
  assert.match(html, /id="preview-overlay"/);
  assert.match(html, /id="graded-toggle"/);
  assert.match(html, /<video id="preview-video"[^>]*controls autoplay muted loop/);
});
