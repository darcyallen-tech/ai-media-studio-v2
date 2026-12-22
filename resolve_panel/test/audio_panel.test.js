"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const kinds = require("../lib/audio_kinds");
const player = require("../lib/audio_player");
const version = require("../lib/version");
const tasks = require("../lib/tasks");

const root = path.join(__dirname, "..");
const repo = path.join(root, "..");

function fakeAudio() {
  const listeners = {};
  return {
    paused: true,
    ended: false,
    currentTime: 0,
    duration: 12,
    src: "",
    play() {
      this.paused = false;
      this.ended = false;
      this._emit("play");
      return Promise.resolve();
    },
    pause() {
      this.paused = true;
      this.pauseCount = (this.pauseCount || 0) + 1;
      this._emit("pause");
    },
    addEventListener(name, fn) {
      (listeners[name] || (listeners[name] = [])).push(fn);
    },
    removeAttribute(name) {
      if (name === "src") this.src = "";
    },
    _emit(name) {
      (listeners[name] || []).forEach((fn) => fn());
    },
  };
}

test("audio kind pills match the main app labels and keep Video SFX clip rules", () => {
  assert.deepEqual(
    kinds.AUDIO_KINDS.map((row) => row.label),
    ["Music", "SFX", "Video SFX", "Voice"],
  );
  assert.equal(kinds.normalizeKind("Voice"), "voiceover");
  assert.equal(kinds.normalizeKind("video-sfx"), "video_sfx");
  assert.equal(kinds.needsSourceClip("sfx"), false);
  assert.equal(kinds.needsSourceClip("video_sfx"), true);
  assert.deepEqual(tasks.catalogQuery("audio", null, kinds.normalizeKind("Voice")), {
    mode: "audio",
    modality: "voiceover",
  });
  assert.match(tasks.missingSource("audio", null, "video_sfx"), /Video SFX/);

  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  const kindsSrc = fs.readFileSync(path.join(root, "lib", "audio_kinds.js"), "utf8");
  const versionSrc = fs.readFileSync(path.join(root, "lib", "version.js"), "utf8");
  const playerSrc = fs.readFileSync(path.join(root, "lib", "audio_player.js"), "utf8");
  assert.match(html, /id="audio-kind-pills"/);
  assert.doesNotMatch(html, /id="audio-kind"/);
  assert.doesNotMatch(html, /audio-kind-field/);
  assert.match(kindsSrc, /root\.aimsAudioKinds/);
  assert.match(versionSrc, /root\.aimsVersion/);
  assert.match(playerSrc, /root\.aimsAudioPlayer/);
  assert.match(renderer, /paintAudioKindPills/);
  assert.match(renderer, /loadModels\(\)/);
  assert.match(renderer, /Video SFX needs a video/);
});

test("inline audio player builds a backend file URL and formats time", () => {
  assert.equal(player.formatTime(0), "0:00");
  assert.equal(player.formatTime(65.9), "1:05");
  assert.equal(
    player.playableUrl({ url: "/library/file?source=generated&rel=sfx.mp3" }, "http://127.0.0.1:8000"),
    "http://127.0.0.1:8000/library/file?source=generated&rel=sfx.mp3",
  );
  assert.equal(
    player.playableUrl({ url: "/outputs/2026-12-22/song.wav" }, "http://127.0.0.1:8001/"),
    "http://127.0.0.1:8001/outputs/2026-12-22/song.wav",
  );
  assert.equal(player.playableUrl({ url: "data:audio/wav;base64,abc" }, "http://127.0.0.1:8000"), "");
  assert.equal(player.playableUrl({ path: "C:\\out\\sfx.mp3" }, "http://127.0.0.1:8000"), "");

  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  assert.match(renderer, /playableUrl\(item, ui\.base\)/);
  assert.match(renderer, /audio-play/);
  assert.match(renderer, /audio-seek/);
  assert.match(renderer, /formatTime/);
});

test("starting one audio result pauses the result that was already playing", async () => {
  const audio = fakeAudio();
  const ctl = player.createPlayer({ createAudio: () => audio });
  ctl.play("a", "http://127.0.0.1:8000/outputs/a.mp3");
  await Promise.resolve();
  assert.equal(ctl.state().path, "a");
  assert.equal(ctl.state().playing, true);

  ctl.play("b", "http://127.0.0.1:8000/outputs/b.mp3");
  await Promise.resolve();
  assert.ok(audio.pauseCount >= 1);
  assert.equal(audio.src, "http://127.0.0.1:8000/outputs/b.mp3");
  assert.equal(ctl.state().path, "b");
  assert.equal(ctl.state().playing, true);

  ctl.toggle("b", "http://127.0.0.1:8000/outputs/b.mp3");
  assert.equal(ctl.state().playing, false);

  ctl.play("b", "http://127.0.0.1:8000/outputs/b.mp3");
  ctl.seek(0.5);
  assert.equal(audio.currentTime, 6);
  ctl.stopIfMissing(["a"]);
  assert.equal(ctl.state().path, "");
  assert.equal(ctl.state().playing, false);
});

test("panel version matches the app and reports a mismatch against the backend", () => {
  const appVersion = fs.readFileSync(path.join(repo, "backend", "app", "__init__.py"), "utf8");
  const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));
  const xml = fs.readFileSync(path.join(root, "manifest.xml"), "utf8");
  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  assert.equal(version.PANEL_VERSION, "2.0.0-rc7");
  assert.match(appVersion, /__version__ = "2.0.0-rc7"/);
  assert.equal(pkg.version, version.PANEL_VERSION);
  assert.match(xml, /<Version>2\.0\.0-rc7<\/Version>/);
  assert.match(html, /id="panel-version"/);
  assert.match(html, /id="version-notice"/);
  assert.equal(version.versionsMatch("2.0.0-rc7", "2.0.0-rc7"), true);
  assert.equal(version.versionsMatch("2.0.0-rc6", "2.0.0-rc7"), false);
  assert.equal(version.mismatchNotice("2.0.0-rc7", "2.0.0-rc7"), "");
  assert.equal(version.mismatchNotice("2.0.0-rc7", ""), "");
  const notice = version.mismatchNotice("0.1.0", "2.0.0-rc7");
  assert.match(notice, /0\.1\.0/);
  assert.match(notice, /2\.0\.0-rc7/);
  assert.match(notice, /install\.ps1/);
  assert.match(notice, /Close Resolve/);
});

test("Windows packaging copies the Resolve panel without tests or the native bridge", () => {
  const script = fs.readFileSync(path.join(repo, "packaging", "build_windows.ps1"), "utf8");
  assert.match(script, /resolve_panel/);
  assert.match(script, /install\.ps1/);
  assert.match(script, /uninstall\.ps1/);
  assert.match(script, /"lib"/);
  assert.doesNotMatch(script, /WorkflowIntegration\.node/);
  assert.doesNotMatch(script, /resolve_panel\\\\test|resolve_panel\\test/);
});
