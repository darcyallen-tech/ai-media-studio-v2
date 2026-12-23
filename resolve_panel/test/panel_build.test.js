"use strict";

const assert = require("node:assert/strict");
const http = require("node:http");
const test = require("node:test");
const client = require("../lib/aims_client");
const layout = require("../lib/layout");
const tasks = require("../lib/tasks");
const bridge = require("../lib/resolve_bridge");

function listen(handler) {
  const server = http.createServer(handler);
  return new Promise((resolve, reject) => {
    server.listen(0, "127.0.0.1", () => resolve({ server, port: server.address().port }));
    server.on("error", reject);
  });
}

function close(server) {
  return new Promise((resolve) => server.close(() => resolve()));
}

function json(res, body) {
  const payload = JSON.stringify(body);
  res.writeHead(200, { "Content-Type": "application/json", "Content-Length": Buffer.byteLength(payload) });
  res.end(payload);
}

test("layout toggle round-trips between a wide bar and a tall side panel", () => {
  const area = { x: 0, y: 0, width: 1600, height: 900 };
  const saved = {};
  let current = "horizontal";
  let bounds = layout.boundsForLayout(current, area, saved[current]);
  assert.ok(bounds.width > bounds.height);
  assert.ok(bounds.width > 1400);
  assert.ok(bounds.y + bounds.height > area.height - 30);

  current = layout.nextLayout(current);
  bounds = layout.boundsForLayout(current, area, saved[current]);
  assert.equal(current, "vertical");
  assert.ok(bounds.height > bounds.width);
  assert.ok(bounds.x > 1000);

  // The old bug stored the tall size under the horizontal slot.
  saved.horizontal = { x: bounds.x, y: bounds.y, width: bounds.width, height: bounds.height };
  current = layout.nextLayout(current);
  bounds = layout.boundsForLayout(current, area, saved.horizontal);
  assert.equal(current, "horizontal");
  assert.ok(bounds.width > 1400);
  assert.ok(bounds.height <= 320);
  assert.ok(bounds.width > bounds.height);

  current = layout.nextLayout(current);
  bounds = layout.boundsForLayout(current, area, null);
  assert.equal(current, "vertical");
  assert.ok(bounds.height > bounds.width);
});

test("horizontal layout sits on the bottom and vertical sits on the right", () => {
  const area = { x: 0, y: 0, width: 1600, height: 900 };
  const wide = layout.defaultBounds("horizontal", area);
  const side = layout.defaultBounds("vertical", area);
  const badge = layout.defaultBounds("min", area);
  assert.ok(wide.y > 400);
  assert.ok(wide.height >= 270 && wide.height <= 320);
  assert.ok(wide.width > 1400);
  assert.equal(badge.width, 80);
  assert.equal(badge.height, 80);
  assert.ok(side.x > 1000);
  assert.ok(side.height > 800);
  assert.ok(badge.x > side.x);
  assert.ok(badge.y > wide.y - 100);
});

test("edit requests keep nano banana layer and perception fields", () => {
  const source = { path: "C:\\frame.png", kind: "image" };
  const layers = tasks.buildRequest(
    "edit",
    { id: "nb-layers", endpoint: "fal-ai/google/nano-banana-3/layer-decomposition" },
    { prompt: "split the room", nano: { thinking: "high", layers: 4, notes: "sofa\nwindow" } },
    source,
  );
  assert.equal(layers.route, "generate");
  assert.equal(layers.body.modality, "i2i");
  assert.equal(layers.body.slots.start_still, "C:\\frame.png");
  assert.equal(layers.body.params.extra.num_layers, 4);
  assert.deepEqual(layers.body.params.extra.layers, ["sofa", "window"]);

  const perception = tasks.nanoExtra("google/nano-banana-3/dense-perception", {
    perception: "instance_segmentation",
    target: "sofa",
  });
  assert.equal(perception.task, "instance_segmentation");
  assert.equal(perception.target, "sofa");
  assert.equal(tasks.nanoCard("x/svg-layering"), "svg");
});

test("audio kind chooses SFX or Video SFX models and attaches the clip", () => {
  assert.deepEqual(tasks.catalogQuery("audio", null, "sfx"), { mode: "audio", modality: "sfx" });
  assert.deepEqual(tasks.catalogQuery("audio", null, "video_sfx"), {
    mode: "audio",
    modality: "video_sfx",
  });
  const sources = {
    frame: { path: "frame.png", kind: "image" },
    clip: { path: "clip.mov", kind: "video" },
  };
  assert.equal(tasks.sourceFor("audio", sources, "sfx"), null);
  assert.equal(tasks.sourceFor("audio", sources, "video_sfx").path, "clip.mov");
  assert.match(tasks.missingSource("audio", null, "video_sfx"), /Video SFX/);
  assert.equal(tasks.missingSource("audio", sources.clip, "video_sfx"), "");

  const sfx = tasks.buildRequest(
    "audio",
    { id: "audio:elevenlabs sfx v3" },
    { prompt: "glass break", duration: "5", audioKind: "sfx" },
    sources.clip,
  );
  assert.equal(sfx.body.modality, "sfx");
  assert.equal(sfx.body.slots.source_video, undefined);

  const videoSfx = tasks.buildRequest(
    "audio",
    { id: "audio:mirelo sfx 2.0" },
    { prompt: "footsteps", duration: "10", audioKind: "video_sfx" },
    sources.clip,
  );
  assert.equal(videoSfx.body.mode, "audio");
  assert.equal(videoSfx.body.modality, "video_sfx");
  assert.equal(videoSfx.body.slots.source_video, "clip.mov");
});

test("upscale and extend pick the source the task needs", () => {
  const sources = {
    frame: { path: "frame.png", kind: "image" },
    clip: { path: "clip.mov", kind: "video" },
  };
  assert.equal(tasks.sourceFor("extend", sources).path, "clip.mov");
  assert.equal(tasks.sourceFor("edit", sources).path, "frame.png");
  assert.match(tasks.missingSource("extend", null), /video/);
  const upscale = tasks.buildRequest(
    "upscale",
    { id: "tool:topaz", default_factor: "2" },
    { resolution: "4" },
    sources.frame,
  );
  assert.equal(upscale.route, "tool");
  assert.equal(upscale.body.source_path, "frame.png");
  assert.equal(upscale.body.factor, "4");
});

test("the panel reads a selected clip without the Python scripting module", async () => {
  const item = {
    GetName: () => "Kitchen",
    GetUniqueId: () => "abc",
    GetMediaPoolItem: () => ({
      GetClipProperty: () => ({ "File Path": "C:\\clips\\kitchen.mov", FPS: "24", Frames: "200" }),
    }),
    GetSourceStartFrame: () => 24,
    GetSourceEndFrame: () => 72,
    GetLeftOffset: () => 24,
    GetRightOffset: () => 1,
    GetStart: () => 48,
    GetTrackTypeAndIndex: () => ["video", 1],
  };
  const resolve = {
    GetProjectManager: () => ({
      GetCurrentProject: () => ({
        GetName: () => "Open House",
        GetCurrentTimeline: () => ({
          GetName: () => "Timeline 1",
          GetSelectedClips: () => [item],
        }),
      }),
    }),
  };
  const read = await bridge.selectedClip(resolve);
  assert.equal(read.ok, true);
  assert.equal(read.payload.path, "C:\\clips\\kitchen.mov");
  assert.equal(read.payload.start_frame, 24);
  assert.equal(read.payload.clip_id, "abc");
  const status = await bridge.hostStatus(resolve);
  assert.match(status.detail, /Open House/);
});

test("send from the panel targets the AI Generated bin and the playhead", async () => {
  const calls = [];
  const folder = { GetName: () => "Master", GetSubFolderList: () => [] };
  const resolve = {
    GetProjectManager: () => ({
      GetCurrentProject: () => ({
        GetName: () => "Open House",
        GetMediaPool: () => ({
          GetRootFolder: () => folder,
          AddSubFolder: (root, name) => {
            calls.push(["bin", name]);
            return { GetName: () => name };
          },
          SetCurrentFolder: () => true,
          ImportMedia: (paths) => {
            calls.push(["import", paths[0]]);
            return [{ name: "shot.png" }];
          },
          AppendToTimeline: (rows) => {
            calls.push(["timeline", rows[0].recordFrame]);
            return true;
          },
        }),
        GetCurrentTimeline: () => ({
          GetName: () => "Timeline 1",
          GetCurrentTimecode: () => "01:00:12:08",
          GetSetting: () => "24",
          AddMarker: () => true,
        }),
      }),
    }),
  };
  const result = await bridge.sendToResolve(resolve, "C:\\out\\shot.png", "timeline");
  assert.equal(result.ok, true);
  assert.deepEqual(calls[0], ["bin", "AI Generated"]);
  assert.deepEqual(calls[1], ["import", "C:\\out\\shot.png"]);
  assert.equal(calls[2][0], "timeline");
});

test("two running studios are reported instead of being treated as one", async () => {
  const first = await listen((req, res) => json(res, { ok: true, app: "AI Media Studio V2", version: "a", panel_api: 1 }));
  const second = await listen((req, res) => json(res, { ok: true, app: "AI Media Studio V2", version: "b", panel_api: 1 }));
  try {
    const found = await client.findAims([first.port, second.port]);
    assert.equal(found.ok, true);
    assert.equal(found.port, first.port);
    assert.equal(found.warning, client.TWO_COPIES);
    assert.match(found.message, /DaVinciResolveScript/);
  } finally {
    await close(first.server);
    await close(second.server);
  }
});
