"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const launch = require("../lib/aims_launch");
const slots = require("../lib/slots");
const tasks = require("../lib/tasks");
const ux = require("../lib/panel_ux");
const math = require("../lib/playhead_math");

const root = path.join(__dirname, "..");

test("auto-launch finds the packaged exe, then the repo script, then fallbacks", () => {
  const files = new Set([
    "C:\\AIMS\\AIMediaStudioV2.exe",
    "C:\\repo\\run_server.py",
    "C:\\repo\\.venv\\Scripts\\pythonw.exe",
    "D:\\fallback\\AIMediaStudioV2.exe",
    path.join("plugin", "aims-location.json"),
  ]);
  const exists = (target) => files.has(target);
  const packaged = launch.resolveLaunch({
    pluginDir: "plugin",
    env: { AIMS_APP_PATH: "C:\\AIMS\\AIMediaStudioV2.exe" },
    exists,
    fallbacks: [],
  });
  assert.equal(packaged.kind, "packaged");
  assert.equal(packaged.command, "C:\\AIMS\\AIMediaStudioV2.exe");
  assert.deepEqual(packaged.args, ["--no-browser"]);
  assert.equal(packaged.windowsHide, true);

  const recorded = launch.resolveLaunch({
    pluginDir: "plugin",
    env: {},
    exists,
    readFile: () => JSON.stringify({ kind: "repo", python: "C:\\repo\\.venv\\Scripts\\python.exe", script: "C:\\repo\\run_server.py", cwd: "C:\\repo" }),
    fallbacks: [],
  });
  assert.equal(recorded.kind, "repo");
  assert.equal(recorded.command, "C:\\repo\\.venv\\Scripts\\pythonw.exe");
  assert.equal(recorded.args[0], "C:\\repo\\run_server.py");
  assert.equal(recorded.args[1], "--no-browser");

  const fallback = launch.resolveLaunch({
    pluginDir: "plugin",
    env: {},
    exists,
    readFile: () => {
      throw new Error("missing");
    },
    fallbacks: ["D:\\fallback\\AIMediaStudioV2.exe"],
  });
  assert.equal(fallback.kind, "packaged");
  assert.equal(fallback.command, "D:\\fallback\\AIMediaStudioV2.exe");
});

test("the panel stops only a server it started, and Open in app hands it off", () => {
  assert.equal(launch.shouldStopOwned({ ownedByPanel: true, pid: 4242, handedOff: false }), true);
  assert.equal(launch.shouldStopOwned({ ownedByPanel: false, pid: 4242, handedOff: false }), false);
  assert.equal(launch.shouldStopOwned({ ownedByPanel: true, pid: 4242, handedOff: true }), false);
  assert.deepEqual(launch.stopCommand(4242, "win32"), { command: "taskkill", args: ["/PID", "4242", "/T"] });

  const recovered = launch.recoverOwnership(
    { pid: 99, owned: true, handedOff: false },
    { kill: () => true },
  );
  assert.equal(recovered.owned, true);
  assert.equal(recovered.pid, 99);

  const handed = launch.recoverOwnership(
    { pid: 99, owned: true, handedOff: true },
    { kill: () => true },
  );
  assert.equal(handed.owned, false);

  const dead = launch.recoverOwnership(
    { pid: 99, owned: true, handedOff: false },
    { kill: () => false },
  );
  assert.equal(dead.owned, false);
  assert.equal(dead.clearLock, true);
});

test("reconnect reloads models and the library after AIMS comes online", () => {
  assert.equal(launch.catalogShouldReload(false, true), true);
  assert.equal(launch.catalogShouldReload(true, true), false);
  assert.equal(launch.catalogShouldReload(false, false), false);
  assert.equal(launch.pollDelayMs({ starting: true }), 500);
  assert.equal(launch.falKeyMissing({ ok: true, keys: { fal: false } }), true);
  assert.equal(launch.falKeyMissing({ ok: true, keys: { fal: true } }), false);
});

test("normalized models keep slot capability fields", () => {
  const row = slots.normalizeModel({
    id: "vision:wan",
    label: "Wan",
    required_slots: ["start_still"],
    optional_slots: ["end_still", "ref_images"],
    supports_end_frame: true,
    size_limits: { max_ref_images: 4 },
    notes: "first and last",
  });
  assert.deepEqual(row.required_slots, ["start_still"]);
  assert.deepEqual(row.optional_slots, ["end_still", "ref_images"]);
  assert.equal(row.supports_end_frame, true);
  assert.equal(row.size_limits.max_ref_images, 4);
  assert.equal(row.notes, "first and last");
});

test("the slot strip follows the model and buildRequest sends end_still and ref_images", () => {
  const model = {
    id: "vision:wan",
    supports_end_frame: true,
    required_slots: ["start_still"],
    optional_slots: ["end_still", "ref_images"],
    size_limits: { max_ref_images: 3 },
  };
  const plan = slots.slotPlan("video", model, "music");
  assert.deepEqual(
    plan.map((row) => row.label),
    ["Start", "End", "Ref 1", "Ref 2", "Ref 3"],
  );
  let state = slots.emptySlots();
  state = slots.placeItem(state, plan, { path: "start.png", kind: "image" }, plan[0]);
  state = slots.placeItem(state, plan, { path: "end.png", kind: "image" }, plan[1]);
  state = slots.placeItem(state, plan, { path: "ref-a.png", kind: "image" }, plan[2]);
  state = slots.placeItem(state, plan, { path: "ref-b.png", kind: "image" }, plan[3]);
  state = slots.reorderSlots(state, plan[2], plan[3]);
  assert.equal(state.ref_images[0].path, "ref-b.png");
  const built = tasks.buildRequest(
    "video",
    model,
    { prompt: "walk", slots: slots.slotPaths(state) },
    slots.primarySource("video", state),
  );
  assert.equal(built.body.slots.start_still, "start.png");
  assert.equal(built.body.slots.end_still, "end.png");
  assert.deepEqual(built.body.slots.ref_images, ["ref-b.png", "ref-a.png"]);
  assert.deepEqual(slots.enhanceImagePaths(state), ["start.png", "end.png", "ref-b.png", "ref-a.png"]);
});

test("Undo Enhance restores the original prompt returned by /enhance", () => {
  const kept = ux.rememberEnhance("a red door", { prompt: "a weathered red door at dusk", original: "a red door" });
  assert.equal(kept.canUndo, true);
  const undone = ux.undoEnhance(kept);
  assert.equal(undone.prompt, "a red door");
  assert.equal(undone.canUndo, false);
});

test("playhead frames format as timecode instead of a raw frame number", () => {
  assert.equal(ux.formatTimecode("01:00:12:04"), "01:00:12:04");
  assert.equal(ux.formatTimecode(24 * 3600 + 12 * 24 + 4, 24), "01:00:12:04");
  assert.equal(math.framesToTimecode(24 * 3600 + 12 * 24 + 4, 24), "01:00:12:04");
  assert.equal(ux.playheadLabel({ record_frame: 86500, fps: 24 }), "01:00:04:04");
  assert.equal(ux.playheadLabel({ timecode: "01:00:12:04" }), "01:00:12:04");
});

test("disabled Pull and Generate explain why they cannot run", () => {
  assert.match(ux.pullDisabledReason({ connected: false }), /offline/);
  assert.match(ux.generateDisabledReason({ connected: true, problem: "Pull a clip first. Extend needs a video." }), /clip/);
  assert.equal(ux.generateDisabledReason({ connected: true, problem: "" }), "");
});

test("install records AIMS location and the panel exposes Refresh, slots, and file paths", () => {
  const install = fs.readFileSync(path.join(root, "install.ps1"), "utf8");
  const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
  const preload = fs.readFileSync(path.join(root, "preload.js"), "utf8");
  const main = fs.readFileSync(path.join(root, "main.js"), "utf8");
  const launchSrc = fs.readFileSync(path.join(root, "lib", "aims_launch.js"), "utf8");
  const renderer = fs.readFileSync(path.join(root, "renderer.js"), "utf8");
  assert.match(install, /aims-location\.json/);
  assert.match(install, /AIMediaStudioV2\.exe/);
  assert.match(install, /run_server\.py/);
  assert.match(html, /id="refresh"/);
  assert.match(html, /id="slot-strip"/);
  assert.match(html, /id="undo-enhance"/);
  assert.match(preload, /getPathForFile/);
  assert.match(preload, /webUtils/);
  assert.match(launchSrc, /windowsHide: true/);
  assert.match(launchSrc, /--no-browser/);
  assert.match(main, /will-quit/);
  assert.match(renderer, /becameOnline/);
  assert.match(renderer, /ctrlKey/);
  assert.doesNotMatch(renderer, /event\.key === "Enter" && !event\.ctrlKey/);
});

test("lockfile helpers round-trip a panel-owned pid", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "aims-lock-"));
  const file = path.join(dir, launch.LOCK_FILE);
  launch.writeLock(file, launch.lockPayload(55));
  const saved = launch.readLock(file);
  assert.equal(saved.pid, 55);
  assert.equal(saved.owned, true);
  launch.clearLock(file);
  assert.equal(launch.readLock(file), null);
});
