"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const kinds = require("../lib/video_kinds");
const tasks = require("../lib/tasks");
const slots = require("../lib/slots");
const hints = require("../lib/model_hints");
const rec = require("../lib/enhance_rec");

const root = path.join(__dirname, "..");

const t2v = {
  id: "vision:happy wan us prime t2v",
  label: "Happy Wan US Prime · Text→Video",
  mode: "video",
  modalities: ["t2v"],
  required_slots: [],
  optional_slots: [],
  notes: "Best current Wan text clip (US Prime).",
};

const i2v = {
  id: "vision:kling v4 i2v",
  label: "Kling 4.0 · Image→Video",
  mode: "video",
  modalities: ["i2v"],
  required_slots: ["start_still"],
  optional_slots: ["end_still"],
  supports_end_frame: true,
  size_limits: { max_ref_images: 0 },
};

const v2v = {
  id: "vision:kling v4 edit",
  label: "Kling 4.0 · Edit Video",
  mode: "video",
  modalities: ["v2v"],
  required_slots: ["source_video"],
  optional_slots: ["start_still", "ref_images"],
  size_limits: { max_ref_images: 8 },
  notes: "Edits a real clip and keeps the motion.",
};

test("video kind pills match Text→Video, Image→Video, and Video→Video", () => {
  assert.deepEqual(
    kinds.VIDEO_KINDS.map((row) => row.label),
    ["Text→Video", "Image→Video", "Video→Video"],
  );
  assert.equal(kinds.normalizeKind("Video→Video"), "v2v");
  assert.equal(kinds.normalizeKind("video-to-video"), "v2v");
  assert.equal(kinds.needsClip("v2v"), true);
  assert.equal(kinds.needsStart("i2v"), true);
  assert.deepEqual(tasks.catalogQuery("video", null, "music", "t2v"), { mode: "video", modality: "t2v" });
  assert.deepEqual(tasks.catalogQuery("video", { kind: "image" }, "music", "i2v"), {
    mode: "video",
    modality: "i2v",
  });
  assert.deepEqual(tasks.catalogQuery("video", { kind: "video" }, "music", "v2v"), {
    mode: "video",
    modality: "v2v",
  });

  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  const main = fs.readFileSync(path.join(root, "main.js"), "utf8");
  assert.match(html, /id="video-kind-pills"/);
  assert.match(html, /lib\/video_kinds\.js/);
  assert.match(renderer, /paintVideoKindPills/);
  assert.match(renderer, /videoKind: currentVideoKind\(\)/);
  assert.match(renderer, /syncVideoKindForItem/);
  assert.match(main, /query && query.videoKind/);
});

test("V2V slot plan shows Clip plus reference images and buildRequest sends source_video", () => {
  const plan = slots.slotPlan("video", v2v, "music", "v2v");
  assert.equal(plan[0].role, "source_video");
  assert.equal(plan[0].label, "Clip");
  assert.ok(plan.some((row) => row.role === "start_still" && row.optional));
  assert.equal(plan.filter((row) => row.role === "ref_images").length, 8);

  let state = slots.emptySlots();
  state = slots.placeItem(state, plan, { path: "clip.mp4", kind: "video", name: "Kitchen.mp4" }, plan[0]);
  state = slots.placeItem(
    state,
    plan,
    { path: "ref.png", kind: "image" },
    plan.find((row) => row.role === "ref_images"),
  );
  assert.equal(state.source_video.path, "clip.mp4");
  assert.equal(slots.primarySource("video", state, "music", "v2v").path, "clip.mp4");

  const built = tasks.buildRequest(
    "video",
    v2v,
    { prompt: "make it dusk", videoKind: "v2v", slots: slots.slotPaths(state) },
    slots.primarySource("video", state, "music", "v2v"),
  );
  assert.equal(built.body.mode, "video");
  assert.equal(built.body.modality, "v2v");
  assert.equal(built.body.slots.source_video, "clip.mp4");
  assert.deepEqual(built.body.slots.ref_images, ["ref.png"]);
  const wan = tasks.buildRequest(
    "video",
    {
      id: "vision:happy wan prime edit",
      label: "Happy Wan Prime · Edit Video",
      modalities: ["v2v"],
      required_slots: ["source_video"],
    },
    { prompt: "photoreal restyle", videoKind: "v2v", slots: { source_video: "clip.mp4" } },
    { path: "clip.mp4", kind: "video" },
  );
  assert.equal(wan.body.model_id, "vision:happy wan prime edit");
  assert.equal(wan.body.slots.source_video, "clip.mp4");
  assert.match(tasks.missingSource("video", null, "music", "v2v"), /Video→Video/);
});

test("pulling or dropping a clip on Video switches to v2v and an image on T2V switches to i2v", () => {
  assert.equal(kinds.kindAfterItem("t2v", { kind: "video" }, slots.emptySlots(), t2v), "v2v");
  assert.equal(kinds.kindAfterItem("i2v", { kind: "video" }, slots.emptySlots(), i2v), "v2v");
  assert.equal(kinds.kindAfterItem("t2v", { kind: "image" }, slots.emptySlots(), t2v), "i2v");
  assert.equal(
    kinds.kindAfterItem(
      "v2v",
      { kind: "image" },
      { source_video: { path: "clip.mp4", kind: "video" }, ref_images: [] },
      v2v,
    ),
    "v2v",
  );

  const t2vPlan = slots.slotPlan("video", t2v, "music", "t2v");
  assert.deepEqual(t2vPlan, []);
  const i2vPlan = slots.slotPlan("video", i2v, "music", "i2v");
  assert.equal(i2vPlan[0].label, "Start");

  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  assert.match(renderer, /await attachItem/);
  assert.match(renderer, /thumb_url/);
  assert.match(renderer, /video-badge/);
  assert.match(renderer, /VIDEO/);
});

test("model hints never ask Text→Video models for a Start image", () => {
  const text = hints.inputHint(t2v, "video", "music", "t2v");
  assert.equal(text, "Text only");
  assert.doesNotMatch(hints.modelHint(t2v, "video", "music", "t2v").text, /Needs Start image/);

  const image = hints.inputHint(i2v, "video", "music", "i2v");
  assert.match(image, /Start \+ End frame/);

  const edit = hints.inputHint(v2v, "video", "music", "v2v");
  assert.match(edit, /Needs video clip/);
  assert.match(edit, /up to 8 refs/);
  assert.doesNotMatch(edit, /^Needs Start image/);

  const inferred = hints.inputHint(t2v, "video", "music");
  assert.equal(inferred, "Text only");
});

test("Enhance Switch can land on a V2V model and keep the clip", () => {
  const switched = rec.switchState(
    {
      task: "video",
      videoKind: "i2v",
      modelId: i2v.id,
      prompt: "relight the kitchen",
      slots: {
        start_still: null,
        end_still: null,
        source_video: { path: "clip.mp4", kind: "video" },
        ref_images: [],
      },
    },
    { id: v2v.id, tab: "video", modality: "v2v" },
    [i2v, v2v],
  );
  assert.equal(switched.task, "video");
  assert.equal(switched.videoKind, "v2v");
  assert.equal(switched.slots.source_video.path, "clip.mp4");
  assert.equal(rec.videoKindForModel(v2v, "t2v"), "v2v");
});

test("Enhance Switch can land on a video upscaler and keep the clip and prompt", () => {
  const upscaler = {
    id: "tool:gemini omni 1.2 video",
    label: "Gemini Omni Flash 1.2 · Upscale Video",
    mode: "tool",
    kind: "video",
    modalities: ["upscale"],
    modality: "upscale",
    required_slots: ["source_video"],
  };
  const parsed = rec.readRecommendation({
    ok: true,
    prompt: "Increase clip quality and deliver a clean Rec.709 grade.",
    recommended_model_id: upscaler.id,
    recommended_label: upscaler.label,
    recommended_reason: "A video upscaler fits this quality request.",
    recommended_tab: "upscale",
    recommended_modality: "upscale",
  });
  const switched = rec.switchState(
    {
      task: "video",
      videoKind: "v2v",
      modelId: v2v.id,
      prompt: "Increase clip quality and deliver a clean Rec.709 grade.",
      slots: {
        start_still: null,
        end_still: null,
        source_video: { path: "clip.mp4", kind: "video" },
        ref_images: [],
      },
    },
    parsed,
    [v2v, upscaler],
  );
  assert.equal(switched.task, "upscale");
  assert.equal(switched.modelId, upscaler.id);
  assert.equal(switched.prompt, "Increase clip quality and deliver a clean Rec.709 grade.");
  assert.equal(switched.slots.source_video.path, "clip.mp4");
  assert.equal(rec.tabForModel(upscaler, "video"), "upscale");
  assert.equal(
    slots.primarySource("upscale", switched.slots, "music", "v2v", upscaler).path,
    "clip.mp4",
  );
  const plan = slots.slotPlan("upscale", upscaler, "music");
  assert.deepEqual(
    plan.map((row) => row.role),
    ["source_video"],
  );
  const kept = slots.compatibleSlots(switched.slots, plan);
  assert.equal(kept.source_video.path, "clip.mp4");
});
