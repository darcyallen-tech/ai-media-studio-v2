"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const slots = require("../lib/slots");
const rec = require("../lib/enhance_rec");
const hints = require("../lib/model_hints");
const errors = require("../lib/error_switch");
const timeline = require("../lib/timeline_watch");
const ux = require("../lib/panel_ux");

const root = path.join(__dirname, "..");

const catalog = [
  {
    id: "studio:img:flux kontext pro",
    label: "Image · Flux Kontext Pro",
    mode: "image",
    modalities: ["i2i"],
    required_slots: ["start_still"],
    optional_slots: [],
    supports_end_frame: false,
    size_limits: { max_ref_images: 1 },
    notes: "FLUX Kontext Pro single-image edit.",
  },
  {
    id: "studio:img:flux 3.1 edit",
    label: "Image · FLUX 3.1 Edit",
    mode: "image",
    modalities: ["i2i", "r2i"],
    required_slots: ["start_still"],
    optional_slots: ["ref_images"],
    supports_end_frame: false,
    size_limits: { max_ref_images: 8 },
    notes: "Best for editing a still on current Flux.",
    aspect_choices: ["16:9", "1:1"],
  },
  {
    id: "vision:veo 3.1 i2v",
    label: "Veo 3.1 · Image→Video",
    mode: "video",
    modalities: ["i2v"],
    required_slots: ["start_still"],
    optional_slots: ["end_still"],
    supports_end_frame: false,
    size_limits: { max_ref_images: 0 },
    duration_enum: ["4", "6", "8"],
    aspect_choices: ["16:9", "9:16"],
    notes: "Still → cinematic move.",
  },
  {
    id: "vision:kling v4 i2v",
    label: "Kling 4.0 · Image→Video",
    mode: "video",
    modalities: ["i2v"],
    required_slots: ["start_still"],
    optional_slots: ["end_still"],
    supports_end_frame: true,
    size_limits: { max_ref_images: 0 },
    duration_enum: ["5", "10"],
    aspect_choices: ["16:9", "9:16", "1:1"],
    notes: "Kling 4.0 I2V.",
  },
  {
    id: "vision:ltx 2.5 fast i2v",
    label: "LTX 2.5 Fast · Image→Video",
    mode: "video",
    modalities: ["i2v"],
    endpoint: "lightricks/ltx-2.5/image-to-video/fast",
    required_slots: ["start_still"],
    optional_slots: ["end_still"],
    supports_end_frame: true,
    duration_enum: ["6", "8", "10"],
    aspect_choices: ["16:9"],
    notes: "Open LTX I2V.",
  },
  {
    id: "audio:elevenlabs sfx v3",
    label: "ElevenLabs Sound Effects V3",
    mode: "audio",
    modality: "sfx",
    modalities: ["sfx"],
    notes: "Default. Text → SFX.",
  },
  {
    id: "audio:mirelo sfx 2.0",
    label: "Mirelo SFX 2.0",
    mode: "audio",
    modality: "video_sfx",
    modalities: ["video_sfx"],
    required_slots: ["source_video"],
    notes: "Video to audio.",
  },
];

test("Enhance recommendation chip text and Switch keep prompt, slots, and undo", () => {
  const media = rec.mediaSummary({
    start_still: { path: "start.png", kind: "image" },
    end_still: { path: "end.png", kind: "image" },
    source_video: null,
    ref_images: [{ path: "ref.png", kind: "image" }],
  });
  assert.equal(media.start, true);
  assert.equal(media.end, true);
  assert.equal(media.refs, 1);
  assert.deepEqual(media.kinds, ["image"]);

  const parsed = rec.readRecommendation({
    ok: true,
    prompt: "enhanced oak door",
    recommended_model_id: "studio:img:flux 3.1 edit",
    recommended_label: "Image · FLUX 3.1 Edit",
    recommended_reason: "Handles extra reference stills.",
    recommended_tab: "edit",
  });
  assert.equal(parsed.id, "studio:img:flux 3.1 edit");
  assert.match(rec.chipText(parsed), /Try Image · FLUX 3.1 Edit — Handles extra reference stills/);
  assert.equal(rec.readRecommendation({ ok: true, prompt: "x" }), null);

  const undo = ux.rememberEnhance("oak door", { original: "oak door", prompt: "enhanced oak door" });
  const switched = rec.switchState(
    {
      task: "edit",
      modelId: "studio:img:flux kontext pro",
      prompt: "enhanced oak door",
      slots: {
        start_still: { path: "start.png", kind: "image" },
        end_still: null,
        source_video: null,
        ref_images: [{ path: "ref.png", kind: "image" }],
      },
      enhanceUndo: undo,
    },
    parsed,
    catalog,
  );
  assert.equal(switched.modelId, "studio:img:flux 3.1 edit");
  assert.equal(switched.prompt, "enhanced oak door");
  assert.equal(switched.slots.start_still.path, "start.png");
  assert.equal(switched.slots.ref_images[0].path, "ref.png");
  assert.equal(switched.enhanceUndo.canUndo, true);
  const undone = ux.undoEnhance(switched.enhanceUndo);
  assert.equal(undone.prompt, "oak door");

  const kept = slots.compatibleSlots(switched.slots, slots.slotPlan("edit", catalog[1], "music"));
  assert.equal(kept.start_still.path, "start.png");
  assert.equal(kept.ref_images[0].path, "ref.png");
});

test("Fal policy and input-mismatch errors produce Switch chips from the live catalog", () => {
  assert.equal(errors.classifyError("content_policy_violation: blocked"), "policy");
  assert.equal(errors.classifyError("NSFW content flagged by safety checker"), "policy");
  assert.equal(errors.classifyError("unsupported aspect ratio 3:2"), "mismatch");
  assert.equal(errors.classifyError("duration 12 is not supported"), "mismatch");
  assert.equal(errors.classifyError("too many reference images"), "mismatch");
  assert.equal(errors.classifyError("network timeout"), "");

  const policy = errors.switchChips(
    "content_policy_violation: flagged",
    catalog.filter((row) => row.mode === "video"),
    "vision:veo 3.1 i2v",
    { aspect: "16:9", duration: "8" },
    { start_still: { path: "a.png" }, ref_images: [] },
  );
  assert.equal(policy.kind, "policy");
  assert.ok(policy.chips.length >= 1 && policy.chips.length <= 2);
  assert.ok(policy.chips.every((chip) => chip.id !== "vision:veo 3.1 i2v"));
  assert.match(policy.chips[0].text, /^Switch to /);
  assert.equal(policy.chips[0].id, "vision:ltx 2.5 fast i2v");

  const mismatch = errors.switchChips(
    "unsupported duration",
    catalog.filter((row) => row.mode === "video"),
    "vision:veo 3.1 i2v",
    { aspect: "16:9", duration: "5" },
    { start_still: { path: "a.png" }, end_still: { path: "b.png" }, ref_images: [] },
  );
  assert.equal(mismatch.kind, "mismatch");
  assert.ok(mismatch.chips.some((chip) => chip.id === "vision:kling v4 i2v"));

  const switched = rec.switchState(
    {
      task: "video",
      modelId: "vision:veo 3.1 i2v",
      prompt: "slow push in",
      slots: {
        start_still: { path: "a.png", kind: "image" },
        end_still: { path: "b.png", kind: "image" },
        source_video: null,
        ref_images: [],
      },
    },
    { id: mismatch.chips[0].id, tab: "video" },
    catalog,
  );
  assert.equal(switched.prompt, "slow push in");
  assert.equal(switched.slots.start_still.path, "a.png");
  assert.equal(switched.slots.end_still.path, "b.png");
});

test("inline model hints stay single-line summaries of catalog inputs", () => {
  const kontext = hints.modelHint(catalog[0], "edit", "music");
  assert.match(kontext.text, /Needs Start image/);
  assert.match(kontext.text, /single-image/);
  assert.ok(kontext.title.length >= kontext.text.length);

  const flux = hints.inputHint(catalog[1], "edit", "music");
  assert.match(flux, /Needs Start image/);
  assert.match(flux, /up to 8 refs/);

  const kling = hints.inputHint(catalog[3], "video", "music", "i2v");
  assert.match(kling, /Start \+ End frame/);

  const sfx = hints.inputHint(catalog[5], "audio", "sfx");
  assert.equal(sfx, "Text only");
  const vsfx = hints.inputHint(catalog[6], "audio", "video_sfx");
  assert.equal(vsfx, "Needs video clip");
});

test("timeline-change warning detects, dismisses, and clears Resolve sources", () => {
  const pulled = timeline.stampItem(
    { path: "frame.png", kind: "image", resolve: { clip_id: "abc", clip_name: "Kitchen" } },
    { project: "Open House", timeline: "Timeline 1" },
  );
  const bag = {
    start_still: pulled,
    end_still: null,
    source_video: null,
    ref_images: [],
  };
  assert.equal(timeline.hasResolveSources(bag), true);
  const recorded = timeline.recordContext(null, { resolve: { project: "Open House", timeline: "Timeline 1" } }, bag);
  assert.equal(recorded.timeline, "Timeline 1");

  const same = timeline.detectChange(recorded, { resolve: { project: "Open House", timeline: "Timeline 1" } }, bag);
  assert.equal(same, null);

  const changed = timeline.detectChange(recorded, { resolve: { project: "Open House", timeline: "Cut 2" } }, bag);
  assert.equal(changed.message, 'Timeline changed to "Cut 2" — sources are from "Timeline 1"');
  const key = timeline.dismissKey(changed);
  assert.ok(key);

  const dropped = { start_still: { path: "local.png", kind: "image" }, ref_images: [] };
  assert.equal(timeline.hasResolveSources(dropped), false);
  assert.equal(timeline.detectChange(recorded, { resolve: { project: "Open House", timeline: "Cut 2" } }, dropped), null);

  const generated = timeline.stampResult({ path: "out.png", kind: "image" }, recorded);
  assert.equal(generated.generatedOn.timeline, "Timeline 1");
  const note = timeline.timelineSendNote(generated.generatedOn, { project: "Open House", timeline: "Cut 2" }, "timeline");
  assert.match(note, /Target timeline: "Cut 2"/);
  assert.match(note, /generated on "Timeline 1"/);
  const sameNote = timeline.timelineSendNote(generated.generatedOn, { project: "Open House", timeline: "Timeline 1" }, "timeline");
  assert.equal(sameNote, 'Target timeline: "Timeline 1".');
});

test("panel markup and renderer wire recommendation, error chips, hints, and timeline warning", () => {
  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  const css = fs.readFileSync(path.join(root, "panel.css"), "utf8");
  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  const main = fs.readFileSync(path.join(root, "main.js"), "utf8");
  assert.match(html, /id="enhance-rec"/);
  assert.match(html, /id="enhance-rec-switch"/);
  assert.match(html, /id="model-hint"/);
  assert.match(html, /id="timeline-warn"/);
  assert.match(html, /id="timeline-keep"/);
  assert.match(html, /id="timeline-clear"/);
  assert.match(html, /id="error-switch"/);
  assert.match(html, /lib\/enhance_rec\.js/);
  assert.match(html, /lib\/error_switch\.js/);
  assert.match(html, /lib\/model_hints\.js/);
  assert.match(html, /lib\/timeline_watch\.js/);
  assert.match(css, /\.model-hint/);
  assert.match(css, /text-overflow: ellipsis/);
  assert.match(css, /\.suggest-chip/);
  assert.match(css, /\.timeline-warn/);
  assert.match(renderer, /recommended_model_id|readRecommendation/);
  assert.match(renderer, /switchToModel/);
  assert.match(renderer, /mediaSummary/);
  assert.match(renderer, /tab: ui\.task/);
  assert.match(renderer, /timelineSendNote/);
  assert.match(renderer, /enhanceUndo/);
  assert.match(main, /query\.modality/);
});
