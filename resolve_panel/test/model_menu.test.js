"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const menu = require("../lib/model_menu");
const tasks = require("../lib/tasks");

const root = path.join(__dirname, "..");

const happyWan = {
  id: "vision:happy wan prime edit",
  label: "Happy Wan Prime · Edit Video",
  endpoint: "alibaba/happy-wan/prime/edit-video",
  modalities: ["v2v"],
  required_slots: ["source_video"],
};

const models = [
  happyWan,
  {
    id: "vision:happy wan us prime edit",
    label: "Happy Wan US Prime · Edit Video",
    endpoint: "alibaba/happy-wan/us/prime/edit-video",
  },
  { id: "vision:kling v4 edit", label: "Kling 4.0 · Edit Video", endpoint: "kling/v4/video-to-video/edit" },
  { id: "studio:vid:ltx retake", label: "Video · LTX 2.3 Retake", endpoint: "fal-ai/ltx-2.3/retake-video" },
  {
    id: "studio:vid:ltx 2.3 quality outpaint",
    label: "Video · LTX 2.3 Quality Outpaint",
    endpoint: "fal-ai/ltx-2.3-quality/outpaint",
  },
  { id: "studio:vid:h3 max recast", label: "Video · H3 Max Recast", endpoint: "minimax/h3-max/recast" },
  {
    id: "studio:vid:grok imagine edit video",
    label: "Video · Grok Imagine Edit Video",
    endpoint: "xai/grok-imagine-video/edit-video",
  },
  { id: "vision:h3 max relight", label: "H3 Max · Relight", endpoint: "minimax/h3-max/relight" },
  { id: "vision:ltx 2.5 hdr", label: "LTX 2.5 · SDR to HDR", endpoint: "lightricks/ltx-2.5/hdr" },
  { id: "vision:sync 3 lipsync", label: "sync-3 · Lipsync (V2V)", endpoint: "fal-ai/sync-lipsync/v3" },
  { id: "vision:descript lipsync 2.5", label: "Descript Lip Sync 2.5", endpoint: "descript/lipsync/v2.5" },
  { id: "vision:future mystery", label: "Future · Mystery V2V", endpoint: "example/future-v2v" },
];

function fakeDom() {
  function node(tag) {
    return {
      tag,
      label: "",
      value: "",
      textContent: "",
      children: [],
      appendChild(child) {
        this.children.push(child);
        return child;
      },
      replaceChildren() {
        this.children = [];
      },
    };
  }
  global.document = {
    createElement: node,
  };
  return node("select");
}

test("V2V labels drop the redundant Video prefix", () => {
  assert.equal(menu.displayLabel("Video · LTX 2.3 Retake"), "LTX 2.3 Retake");
  assert.equal(menu.displayLabel("Video · LTX 2.3 Quality Outpaint"), "LTX 2.3 Quality Outpaint");
  assert.equal(menu.displayLabel("Video · H3 Max Recast"), "H3 Max Recast");
  assert.equal(menu.displayLabel("Video · Grok Imagine Edit Video"), "Grok Imagine Edit Video");
  assert.equal(menu.displayLabel("Happy Wan Prime · Edit Video"), "Happy Wan Prime · Edit Video");
});

test("V2V models group into Edit, VFX, Lipsync, and Other", () => {
  assert.equal(menu.v2vGroup(happyWan), "Edit & Restyle");
  assert.equal(menu.v2vGroup(models[3]), "Edit & Restyle");
  assert.equal(menu.v2vGroup(models[4]), "VFX, Relight & Reframe");
  assert.equal(menu.v2vGroup(models[7]), "VFX, Relight & Reframe");
  assert.equal(menu.v2vGroup(models[9]), "Lipsync");
  assert.equal(menu.v2vGroup(models[11]), "Other V2V");
  const groups = menu.groupedV2VModels(models);
  assert.deepEqual(
    groups.map((group) => group.label),
    ["Edit & Restyle", "VFX, Relight & Reframe", "Lipsync", "Other V2V"],
  );
  const groupedIds = groups.flatMap((group) => group.models.map((row) => row.id));
  assert.deepEqual(groupedIds.sort(), models.map((row) => row.id).sort());
});

test("V2V dropdown paints optgroups and clean labels", () => {
  const select = fakeDom();
  const chosen = menu.paintModelSelect(select, models, {
    groupV2V: true,
    selectedId: happyWan.id,
  });
  assert.equal(chosen, happyWan.id);
  assert.equal(select.children[0].tag, "optgroup");
  assert.deepEqual(
    select.children.map((group) => group.label),
    ["Edit & Restyle", "VFX, Relight & Reframe", "Lipsync", "Other V2V"],
  );
  const labels = select.children.flatMap((group) => group.children.map((option) => option.textContent));
  assert.ok(labels.includes("Happy Wan Prime · Edit Video"));
  assert.ok(labels.includes("LTX 2.3 Retake"));
  assert.ok(labels.includes("H3 Max Recast"));
  assert.ok(labels.includes("Grok Imagine Edit Video"));
  assert.equal(labels.some((label) => /^Video · /.test(label)), false);
});

test("Happy Wan Edit Video request keeps the source clip", () => {
  const built = tasks.buildRequest(
    "video",
    happyWan,
    { prompt: "photoreal restyle", videoKind: "v2v", slots: { source_video: "clip.mp4" } },
    { path: "clip.mp4", kind: "video" },
  );
  assert.equal(built.route, "generate");
  assert.equal(built.body.modality, "v2v");
  assert.equal(built.body.model_id, happyWan.id);
  assert.equal(built.body.slots.source_video, "clip.mp4");
});

test("panel loads the model menu helper and groups Video to Video", () => {
  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  assert.match(html, /lib\/model_menu\.js/);
  assert.match(renderer, /aimsModelMenu/);
  assert.match(renderer, /groupV2V/);
  assert.match(renderer, /currentVideoKind\(\) === "v2v"/);
});

const imageUpscale = {
  id: "tool:topaz",
  label: "Topaz Upscale",
  kind: "image",
  mode: "tool",
  modalities: ["upscale"],
  required_slots: ["start_still"],
};

const videoUpscale = {
  id: "tool:gemini omni 1.2 video",
  label: "Gemini Omni Flash 1.2 · Upscale Video",
  kind: "video",
  mode: "tool",
  modalities: ["upscale"],
  required_slots: ["source_video"],
};

const ltxUpscale = {
  id: "tool:ltx 2.5 video",
  label: "LTX 2.5 Video Upscale",
  kind: "video",
  endpoint: "lightricks/ltx-2.5/upscale",
};

test("Upscale dropdown groups Image Upscalers and Video Upscalers", () => {
  assert.equal(menu.upscaleKind(imageUpscale), "image");
  assert.equal(menu.upscaleKind(videoUpscale), "video");
  assert.equal(menu.upscaleKind(ltxUpscale), "video");
  const groups = menu.groupedUpscaleModels([imageUpscale, videoUpscale, ltxUpscale]);
  assert.deepEqual(
    groups.map((group) => group.label),
    ["Image Upscalers", "Video Upscalers"],
  );
  assert.deepEqual(
    groups[1].models.map((row) => row.id),
    [videoUpscale.id, ltxUpscale.id],
  );
  const select = fakeDom();
  const chosen = menu.paintModelSelect(select, [imageUpscale, videoUpscale, ltxUpscale], {
    groupUpscale: true,
    selectedId: videoUpscale.id,
  });
  assert.equal(chosen, videoUpscale.id);
  assert.deepEqual(
    select.children.map((group) => group.label),
    ["Image Upscalers", "Video Upscalers"],
  );
  const labels = select.children.flatMap((group) => group.children.map((option) => option.textContent));
  assert.ok(labels.includes("Gemini Omni Flash 1.2 · Upscale Video"));
  assert.ok(labels.includes("LTX 2.5 Video Upscale"));
  assert.ok(labels.includes("Topaz Upscale"));
});

test("Upscale tab loads both image and video tools and sends source_video", () => {
  assert.deepEqual(tasks.catalogQuery("upscale", null), {
    mode: "tool",
    modality: "upscale",
    kind: "all",
  });
  const built = tasks.buildRequest(
    "upscale",
    videoUpscale,
    {
      prompt: "Increase the image quality of the video clip",
      resolution: "1080p",
      slots: { source_video: "clip.mp4" },
    },
    { path: "clip.mp4", kind: "video" },
  );
  assert.equal(built.route, "tool");
  assert.equal(built.body.kind, "video");
  assert.equal(built.body.source_path, "clip.mp4");
  assert.equal(built.body.model_id, videoUpscale.id);

  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  const main = fs.readFileSync(path.join(root, "main.js"), "utf8");
  assert.match(html, /lib\/model_menu\.js/);
  assert.match(renderer, /groupUpscale/);
  assert.match(main, /\["image", "video"\]/);
  assert.match(main, /kind=\$\{encodeURIComponent\(kind\)\}/);
});
