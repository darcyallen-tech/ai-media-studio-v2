"use strict";

const fs = require("fs");
const path = require("path");

const STARTING_MESSAGE = "Starting AIMS…";
const START_TIMEOUT_MS = 30000;
const START_POLL_MS = 500;
const LOCATION_FILE = "aims-location.json";
const LOCK_FILE = "aims-panel.lock.json";
const MISSING_APP =
  "Couldn't find AI Media Studio. Re-run resolve_panel/install.ps1, or set AIMS_APP_PATH.";
const FAL_KEY_HINT =
  "Fal key is missing. Open AI Media Studio Settings, paste the Fal key, then press Refresh.";

function fileExists(target, exists) {
  if (!target) return false;
  if (typeof exists === "function") return !!exists(target);
  try {
    return fs.existsSync(target);
  } catch (err) {
    return false;
  }
}

function readJson(file, readFile) {
  try {
    const text = typeof readFile === "function" ? readFile(file) : fs.readFileSync(file, "utf8");
    const parsed = JSON.parse(String(text || "").replace(/^\uFEFF/, ""));
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch (err) {
    return null;
  }
}

function packagedLaunch(exe, cwd) {
  return {
    kind: "packaged",
    command: exe,
    args: ["--no-browser"],
    cwd: cwd || path.dirname(exe),
    windowsHide: true,
  };
}

function repoLaunch(python, script, cwd) {
  return {
    kind: "repo",
    command: python,
    args: [script, "--no-browser"],
    cwd: cwd || path.dirname(script),
    windowsHide: true,
  };
}

function pythonBeside(pythonPath) {
  const raw = String(pythonPath || "");
  if (!raw) return raw;
  if (/pythonw\.exe$/i.test(raw)) return raw;
  if (/python\.exe$/i.test(raw)) return raw.replace(/python\.exe$/i, "pythonw.exe");
  return raw;
}

function launchFromRecord(record, exists) {
  if (!record || typeof record !== "object") return null;
  const kind = String(record.kind || "");
  if (kind === "packaged" || record.exe) {
    const exe = String(record.exe || record.path || "");
    if (exe && fileExists(exe, exists)) return packagedLaunch(exe, record.cwd);
  }
  if (kind === "repo" || record.script) {
    const script = String(record.script || "");
    const python = pythonBeside(record.python || record.pythonw || "python");
    if (script && fileExists(script, exists) && python) {
      const chosen = fileExists(python, exists) ? python : String(record.python || python);
      return repoLaunch(chosen, script, record.cwd);
    }
  }
  return null;
}

function launchFromPath(target, exists) {
  const raw = String(target || "").trim();
  if (!raw) return null;
  const lower = raw.toLowerCase();
  if (lower.endsWith(".exe") && fileExists(raw, exists)) return packagedLaunch(raw);
  if (lower.endsWith("run_server.py") && fileExists(raw, exists)) {
    return repoLaunch("python", raw);
  }
  if (!fileExists(raw, exists)) return null;
  const exe = path.join(raw, "AIMediaStudioV2.exe");
  if (fileExists(exe, exists)) return packagedLaunch(exe, raw);
  const script = path.join(raw, "run_server.py");
  if (fileExists(script, exists)) {
    const venvWin = path.join(raw, ".venv", "Scripts", "pythonw.exe");
    const venvWinPy = path.join(raw, ".venv", "Scripts", "python.exe");
    const venvNix = path.join(raw, ".venv", "bin", "python");
    let python = "python";
    if (fileExists(venvWin, exists)) python = venvWin;
    else if (fileExists(venvWinPy, exists)) python = pythonBeside(venvWinPy);
    else if (fileExists(venvNix, exists)) python = venvNix;
    return repoLaunch(python, script, raw);
  }
  return null;
}

function fallbackPaths(pluginDir) {
  const dir = pluginDir || "";
  const parent = dir ? path.dirname(dir) : "";
  const local = process.env.LOCALAPPDATA || "";
  const home = process.env.USERPROFILE || process.env.HOME || "";
  const rows = [];
  if (parent) {
    rows.push(path.join(parent, "AIMediaStudioV2.exe"));
    rows.push(path.join(parent, "run_server.py"));
    rows.push(parent);
  }
  if (local) {
    rows.push(path.join(local, "AI Media Studio V2", "AIMediaStudioV2.exe"));
    rows.push(path.join(local, "Programs", "AI Media Studio V2", "AIMediaStudioV2.exe"));
  }
  if (home) {
    rows.push(path.join(home, "AIMediaStudioV2", "AIMediaStudioV2.exe"));
    rows.push(path.join(home, "ai-media-studio-v2", "run_server.py"));
  }
  rows.push("C:\\AIMediaStudioV2\\AIMediaStudioV2.exe");
  rows.push("F:\\Dev\\ai-media-studio-v2\\run_server.py");
  return rows;
}

function resolveLaunch(options) {
  const opts = options || {};
  const env = opts.env || process.env;
  const exists = opts.exists;
  const pluginDir = opts.pluginDir || "";
  const fromEnv = launchFromPath(env.AIMS_APP_PATH, exists);
  if (fromEnv) return fromEnv;
  const locationFile = opts.locationFile || (pluginDir ? path.join(pluginDir, LOCATION_FILE) : "");
  if (locationFile && fileExists(locationFile, exists)) {
    const recorded = launchFromRecord(readJson(locationFile, opts.readFile), exists);
    if (recorded) return recorded;
  }
  const extras = Array.isArray(opts.fallbacks) ? opts.fallbacks : fallbackPaths(pluginDir);
  for (const candidate of extras) {
    const found = launchFromPath(candidate, exists);
    if (found) return found;
  }
  return null;
}

function spawnOptions(plan) {
  return {
    cwd: plan && plan.cwd,
    detached: true,
    stdio: "ignore",
    windowsHide: true,
    env: Object.assign({}, process.env, { AMS_DEV: "0" }),
  };
}

function lockPayload(pid, extra) {
  return {
    pid: Number(pid) || 0,
    owned: true,
    handedOff: false,
    startedAt: new Date().toISOString(),
    ...(extra || {}),
  };
}

function readLock(file, readFile) {
  const body = readJson(file, readFile);
  if (!body || !body.pid) return null;
  return {
    pid: Number(body.pid) || 0,
    owned: body.owned !== false,
    handedOff: !!body.handedOff,
    startedAt: body.startedAt || "",
  };
}

function writeLock(file, payload, writeFile) {
  const text = JSON.stringify(payload);
  if (typeof writeFile === "function") {
    writeFile(file, text);
    return;
  }
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text);
}

function clearLock(file, unlink) {
  try {
    if (typeof unlink === "function") unlink(file);
    else fs.unlinkSync(file);
  } catch (err) {
    // A missing lockfile is already clean.
  }
}

function pidAlive(pid, kill) {
  const id = Number(pid);
  if (!id) return false;
  try {
    if (typeof kill === "function") return !!kill(id, 0);
    process.kill(id, 0);
    return true;
  } catch (err) {
    return false;
  }
}

function recoverOwnership(lock, helpers) {
  const api = helpers || {};
  if (!lock || !lock.pid) return { owned: false, pid: 0, clearLock: true };
  const alive = pidAlive(lock.pid, api.kill);
  if (!alive) return { owned: false, pid: 0, clearLock: true };
  if (lock.handedOff) return { owned: false, pid: lock.pid, clearLock: false };
  return { owned: true, pid: lock.pid, clearLock: false };
}

function shouldStopOwned(state) {
  const row = state || {};
  if (!row.ownedByPanel) return false;
  if (row.handedOff) return false;
  if (!row.pid) return false;
  return true;
}

function stopCommand(pid, platform) {
  const id = Number(pid);
  if (!id) return null;
  if ((platform || process.platform) === "win32") {
    return { command: "taskkill", args: ["/PID", String(id), "/T"] };
  }
  return { command: "kill", args: ["-TERM", String(id)] };
}

function falKeyMissing(aims) {
  return !!(aims && aims.ok && aims.keys && aims.keys.fal === false);
}

function catalogShouldReload(wasOk, nowOk) {
  return !wasOk && !!nowOk;
}

function pollDelayMs(aims) {
  if (aims && aims.starting) return START_POLL_MS;
  if (!aims || !aims.ok) return 2000;
  return 8000;
}

module.exports = {
  STARTING_MESSAGE,
  START_TIMEOUT_MS,
  START_POLL_MS,
  LOCATION_FILE,
  LOCK_FILE,
  MISSING_APP,
  FAL_KEY_HINT,
  packagedLaunch,
  repoLaunch,
  pythonBeside,
  launchFromRecord,
  launchFromPath,
  fallbackPaths,
  resolveLaunch,
  spawnOptions,
  lockPayload,
  readLock,
  writeLock,
  clearLock,
  pidAlive,
  recoverOwnership,
  shouldStopOwned,
  stopCommand,
  falKeyMissing,
  catalogShouldReload,
  pollDelayMs,
};
