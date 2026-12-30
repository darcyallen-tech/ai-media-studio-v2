"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const slots = require("../lib/slots");
const errors = require("../lib/errors");

const root = path.join(__dirname, "..");

test("vertical source strip stays in flow above tabs, prompt, and Model", () => {
  const css = fs.readFileSync(path.join(root, "panel.css"), "utf8");
  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  assert.match(css, /body\.layout-vertical \.source[\s\S]*flex:\s*0 0 auto/);
  assert.match(css, /body\.layout-vertical \.slot-strip[\s\S]*flex:\s*0 0 auto/);
  assert.match(css, /\.slot-strip \{[\s\S]*flex:\s*0 0 auto/);
  assert.match(css, /\.source \{[\s\S]*flex:\s*0 0 auto/);
  assert.match(css, /\.model-row \{[\s\S]*flex-wrap:\s*nowrap/);
  assert.match(css, /#model \{[^}]*min-width:\s*0/);
  assert.match(html, /class="model-label">Model</);
  assert.match(html, /lib\/errors\.js/);
  const sourceAt = html.indexOf('class="col source"');
  const tabsAt = html.indexOf('id="tabs"');
  const promptAt = html.indexOf('id="prompt"');
  const modelAt = html.indexOf('class="model-row"');
  assert.ok(sourceAt >= 0 && sourceAt < tabsAt && tabsAt < promptAt && promptAt < modelAt);
});

test("video upscaler source strip shows Clip without an empty Start slot", () => {
  const video = {
    id: "tool:seedvr video",
    kind: "video",
    required_slots: ["source_video"],
    optional_slots: [],
  };
  const image = {
    id: "tool:seedvr",
    kind: "image",
    required_slots: ["start_still"],
    optional_slots: [],
  };
  const videoPlan = slots.slotPlan("upscale", video, "music");
  assert.deepEqual(
    videoPlan.map((row) => row.role),
    ["source_video"],
  );
  const imagePlan = slots.slotPlan("upscale", image, "music");
  assert.deepEqual(
    imagePlan.map((row) => row.role),
    ["start_still"],
  );
});

test("raw Fal 422 dump becomes one readable panel sentence", () => {
  const raw =
    "RAW fal: FalClientHTTPError: [{'loc': ['body', 'target_resolution'], " +
    "'msg': 'The video is already at or larger than the target resolution. " +
    "If you wish to upscale it further, please use a higher target resolution " +
    "or use factor-based upscale mode.', 'type': 'value_error', 'input': '1080p'}] " +
    "| message=[{'loc': ['body', 'target_resolution'], 'msg': 'The video is already " +
    "at or larger than the target resolution.', 'type': 'value_error'}] " +
    "| args=([...], 422, [{'content-type': 'application/json'}], 'x-fal-served-from': 'x') " +
    "fal (fal-ai/seedvr/upscale/video): Request rejected.";
  const text = errors.formatPanelError(raw);
  assert.equal(
    text,
    "SeedVR2 Video Upscale: The video is already at or larger than 1080p. Pick a higher target resolution or use factor mode.",
  );
  assert.doesNotMatch(text, /FalClientHTTPError|x-fal-served-from|args=|docs\.fal\.ai|content-type/i);
  assert.equal(text.split("already at or larger").length, 2);
});
