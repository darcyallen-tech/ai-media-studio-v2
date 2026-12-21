import assert from "node:assert/strict";
import test from "node:test";
import { inputPlan } from "./types.ts";

test("Video SFX asks for a source clip", () => {
  const plan = inputPlan("video_sfx", null, "audio");
  assert.equal(plan.source, "video");
  assert.equal(plan.sourceOptional, undefined);
});

test("plain SFX does not require a source clip", () => {
  const plan = inputPlan("sfx", null, "audio");
  assert.equal(plan.source, undefined);
});
