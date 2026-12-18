"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
const results = require("../lib/results");

const OLD_SFX =
  "20260914_183837_model-el-sfx-v2_audio-sfx_prompt-ambient-forest-atmosphere.mp3";

test("a finished upscale is first and selected ahead of older library files", () => {
  const now = Date.parse("2026-12-13T18:40:00Z");
  const library = [
    {
      path: "C:\\out\\older-today.png",
      name: "older-today.png",
      kind: "image",
      mtime: Date.parse("2026-12-13T18:20:00Z") / 1000,
      thumb_url: "/library/thumb?rel=older-today.png",
    },
    {
      path: "C:\\old\\sfx.mp3",
      name: OLD_SFX,
      kind: "audio",
      mtime: Date.parse("2026-09-14T18:38:37Z") / 1000,
    },
  ];
  for (let i = 0; i < 30; i += 1) {
    library.push({
      path: `C:\\old\\${i}.mp3`,
      name: `20260914_old_${i}.mp3`,
      kind: "audio",
      mtime: Date.parse("2026-09-14T18:00:00Z") / 1000,
    });
  }
  const fresh = results.cardsFromGenerate({
    local_paths: ["C:\\out\\upsample.png"],
    result_paths: ["/outputs/2026-12-13/upsample.png"],
  });
  fresh[0].created = new Date(now).toISOString();
  fresh[0].mtime = now / 1000;
  const session = results.mergeResults(fresh, library, {
    sessionOnly: true,
    sessionStartMs: Date.parse("2026-12-13T18:00:00Z"),
    limit: 24,
  });
  assert.equal(session[0].path, "C:\\out\\upsample.png");
  assert.equal(session[0].kind, "image");
  assert.equal(session[0].thumb_url, "/outputs/2026-12-13/upsample.png");
  assert.equal(session.some((row) => String(row.path).includes("\\old\\")), false);
  assert.ok(session.some((row) => row.path === "C:\\out\\older-today.png"));
  assert.ok(session[0].mtime >= session[1].mtime);

  const whole = results.mergeResults(fresh, library, { sessionOnly: false, limit: 48 });
  assert.equal(whole[0].path, "C:\\out\\upsample.png");
  assert.ok(whole.length > session.length);
  assert.equal(results.shortName(OLD_SFX), "ambient forest atmosphere");
});

test("image, video, audio, svg, layers, and perception files all become results", () => {
  const cards = results.cardsFromGenerate({
    local_paths: [
      "C:\\out\\upsample.png",
      "C:\\out\\edit.webp",
      "C:\\out\\clip.mp4",
      "C:\\out\\room.svg",
      "C:\\out\\layer-bg.png",
      "C:\\out\\layer-sofa.png",
      "C:\\out\\depth.png",
      "C:\\out\\sfx.mp3",
    ],
    result_paths: [
      "/outputs/upsample.png",
      "/outputs/edit.webp",
      "/outputs/clip.mp4",
      "/outputs/room.svg",
      "/outputs/layer-bg.png",
      "/outputs/layer-sofa.png",
      "/outputs/depth.png",
      "/outputs/sfx.mp3",
    ],
  });
  assert.deepEqual(
    cards.map((card) => card.kind),
    ["image", "image", "video", "svg", "image", "image", "image", "audio"],
  );
  assert.equal(cards[3].thumb_url, "/outputs/room.svg");
  assert.equal(cards[2].thumb_url, "");
  assert.equal(cards[7].thumb_url, "");
  assert.equal(results.kindFromName("perception.png"), "image");
});

test("windows and slash paths for the same file stay one result", () => {
  const rows = results.mergeResults(
    [{ path: "C:\\out\\upsample.png", kind: "image", fresh: true, created: "2026-12-13T18:40:00Z" }],
    [{ path: "C:/out/upsample.png", kind: "image", thumb_url: "/library/thumb?rel=upsample.png", mtime: 1 }],
  );
  assert.equal(rows.length, 1);
  assert.equal(rows[0].thumb_url, "/library/thumb?rel=upsample.png");
  assert.equal(rows[0].fresh, true);
});
