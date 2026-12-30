"use strict";

const { app, BrowserWindow, ipcMain, dialog, shell, screen } = require("electron");
const { spawn } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");
const client = require("./lib/aims_client");
const launch = require("./lib/aims_launch");
const layout = require("./lib/layout");
const tasks = require("./lib/tasks");
const slots = require("./lib/slots");
const bridge = require("./lib/resolve_bridge");
const preview = require("./lib/preview");
const panelVersion = require("./lib/version");
const falErrors = require("./lib/errors");

const PLUGIN_ID = "com.aims.studio.panel";

let mainWindow = null;
let resolveObj = null;
let bridgeState = {
  inside: false,
  detail: "Resolve offline",
};
let bridgeReady = null;
let activeRequest = null;
let applyingLayout = false;
let minHovered = false;
let renderCancel = false;
let renderActive = false;
let launchState = {
  starting: false,
  startedAt: 0,
  ownedByPanel: false,
  handedOff: false,
  pid: 0,
  child: null,
  error: "",
};
let windowState = {
  layout: "horizontal",
  pinned: false,
  restoreLayout: "horizontal",
  layoutChosen: false,
  bounds: {},
};

function stateFile() {
  return path.join(app.getPath("userData"), "panel-window.json");
}

function loadState() {
  try {
    const saved = JSON.parse(fs.readFileSync(stateFile(), "utf8"));
    if (saved && typeof saved === "object") windowState = { ...windowState, ...saved };
  } catch (err) {
    windowState = windowState;
  }
  windowState = layout.migrateWindowState(windowState);
  // A saved size from before the toggle resized the window is ignored.
  // Until the layout button has been used, the panel opens as the bottom bar.
  if (windowState.layout === "min") {
    windowState.layout = windowState.restoreLayout === "vertical" ? "vertical" : "horizontal";
  }
  if (!windowState.layoutChosen) {
    windowState.layout = "horizontal";
    windowState.restoreLayout = "horizontal";
  }
}

function saveState() {
  if (process.env.AIMS_PANEL_PREVIEW === "1") return;
  try {
    fs.mkdirSync(path.dirname(stateFile()), { recursive: true });
    fs.writeFileSync(stateFile(), JSON.stringify(windowState));
  } catch (err) {
    // A failed save must not stop the panel.
  }
}

function workArea() {
  if (!mainWindow) return screen.getPrimaryDisplay().workArea;
  return screen.getDisplayMatching(mainWindow.getBounds()).workArea;
}

function idleMinBounds() {
  const area = workArea();
  return layout.boundsForLayout("min", area, windowState.bounds.min);
}

function placeWindow(nextLayout) {
  if (!mainWindow) return;
  const area = workArea();
  const idle = nextLayout === "min" ? idleMinBounds() : null;
  const bounds =
    nextLayout === "min" && minHovered ? layout.hoverBounds(idle, area) : layout.boundsForLayout(nextLayout, area, windowState.bounds[nextLayout]);
  applyingLayout = true;
  windowState.layout = nextLayout;
  mainWindow.setResizable(true);
  mainWindow.setMinimumSize(64, 64);
  mainWindow.setBounds(bounds);
  let got = mainWindow.getBounds();
  if (Math.abs(got.width - bounds.width) > 40 || Math.abs(got.height - bounds.height) > 40) {
    mainWindow.setSize(Math.round(bounds.width), Math.round(bounds.height));
    mainWindow.setPosition(Math.round(bounds.x), Math.round(bounds.y));
    got = mainWindow.getBounds();
  }
  const minSize = layout.minSizeFor(nextLayout);
  mainWindow.setMinimumSize(Math.min(got.width, minSize.width), Math.min(got.height, minSize.height));
  mainWindow.setAlwaysOnTop(nextLayout === "min" || windowState.pinned);
  mainWindow.setResizable(nextLayout !== "min");
  applyingLayout = false;
  if (nextLayout === "min") {
    windowState.bounds.min = idle;
  } else if (layout.shapeOk(nextLayout, got, area)) {
    windowState.bounds[nextLayout] = got;
  }
  saveState();
  if (mainWindow.webContents && !mainWindow.webContents.isLoading()) {
    mainWindow.webContents.send("aims:layout-changed", {
      layout: nextLayout,
      pinned: windowState.pinned,
      showCard: nextLayout === "min" && (minHovered || process.env.AIMS_PANEL_PREVIEW === "1"),
    });
  }
}

function rememberBounds() {
  if (applyingLayout || !mainWindow) return;
  const area = workArea();
  const bounds = mainWindow.getBounds();
  if (windowState.layout === "min") {
    windowState.bounds.min = {
      x: bounds.x + bounds.width - layout.MIN_IDLE,
      y: bounds.y + bounds.height - layout.MIN_IDLE,
      width: layout.MIN_IDLE,
      height: layout.MIN_IDLE,
    };
    saveState();
    return;
  }
  if (!layout.shapeOk(windowState.layout, bounds, area)) return;
  windowState.bounds[windowState.layout] = bounds;
  saveState();
}

function asPromise(value) {
  if (value && typeof value.then === "function") return value;
  return Promise.resolve(value);
}

function loadBridge() {
  if (process.env.AIMS_PANEL_PREVIEW === "1") {
    return Promise.resolve(bridgeState);
  }
  let WorkflowIntegration;
  try {
    WorkflowIntegration = require("./WorkflowIntegration.node");
  } catch (err) {
    bridgeState = { inside: false, detail: "Resolve offline" };
    return Promise.resolve(bridgeState);
  }
  return (async () => {
    let opened = null;
    try {
      if (typeof WorkflowIntegration.InitializePromise === "function") {
        const ok = await asPromise(WorkflowIntegration.InitializePromise(PLUGIN_ID));
        if (ok && typeof WorkflowIntegration.GetResolvePromise === "function") {
          opened = await asPromise(WorkflowIntegration.GetResolvePromise());
        } else if (ok) opened = await asPromise(WorkflowIntegration.GetResolve());
      } else if (WorkflowIntegration.Initialize(PLUGIN_ID)) {
        opened = WorkflowIntegration.GetResolve();
      }
    } catch (err) {
      opened = null;
    }
    if (typeof WorkflowIntegration.SetAPITimeout === "function") {
      try {
        WorkflowIntegration.SetAPITimeout(20);
      } catch (err) {
        // Timeout support is optional.
      }
    }
    const cleanup = () => {
      try {
        WorkflowIntegration.CleanUp();
      } catch (err) {
        // Resolve may already be gone.
      }
    };
    if (!opened) {
      cleanup();
      bridgeState = { inside: false, detail: "Resolve didn't connect" };
      return bridgeState;
    }
    resolveObj = opened;
    app.on("will-quit", cleanup);
    bridgeState = await bridge.hostStatus(opened);
    return bridgeState;
  })();
}

async function ensureBridge() {
  if (!bridgeReady) bridgeReady = loadBridge();
  bridgeState = await bridgeReady;
  return bridgeState;
}

function senderOk(event) {
  return !!(mainWindow && event && event.senderFrame === mainWindow.webContents.mainFrame);
}

function lockFile() {
  return path.join(app.getPath("userData"), launch.LOCK_FILE);
}

function persistLock() {
  if (!launchState.ownedByPanel || !launchState.pid) {
    launch.clearLock(lockFile());
    return;
  }
  launch.writeLock(
    lockFile(),
    launch.lockPayload(launchState.pid, { handedOff: launchState.handedOff }),
  );
}

function adoptExistingLock() {
  const saved = launch.readLock(lockFile());
  const recovered = launch.recoverOwnership(saved);
  if (recovered.clearLock) launch.clearLock(lockFile());
  if (recovered.owned) {
    launchState.ownedByPanel = true;
    launchState.pid = recovered.pid;
    launchState.handedOff = false;
  }
}

function markHandedOff() {
  if (!launchState.ownedByPanel) return;
  launchState.handedOff = true;
  persistLock();
}

function stopOwnedServer() {
  if (!launch.shouldStopOwned(launchState)) {
    if (launchState.handedOff) launch.clearLock(lockFile());
    return;
  }
  const plan = launch.stopCommand(launchState.pid, process.platform);
  if (plan) {
    try {
      if (process.platform === "win32") {
        spawn(plan.command, plan.args, { windowsHide: true, stdio: "ignore" });
      } else {
        process.kill(launchState.pid, "SIGTERM");
      }
    } catch (err) {
      // The studio may already have exited.
    }
  }
  launchState.ownedByPanel = false;
  launchState.pid = 0;
  launch.clearLock(lockFile());
}

function startAims() {
  if (launchState.starting) return;
  const plan = launch.resolveLaunch({ pluginDir: __dirname, env: process.env });
  if (!plan) {
    launchState.error = launch.MISSING_APP;
    launchState.starting = false;
    return;
  }
  try {
    const child = spawn(plan.command, plan.args, launch.spawnOptions(plan));
    child.unref();
    launchState.child = child;
    launchState.pid = child.pid || 0;
    launchState.ownedByPanel = !!launchState.pid;
    launchState.handedOff = false;
    launchState.starting = true;
    launchState.startedAt = Date.now();
    launchState.error = "";
    persistLock();
    child.on("exit", () => {
      if (launchState.child === child) launchState.child = null;
    });
  } catch (err) {
    launchState.starting = false;
    launchState.error = launch.MISSING_APP;
  }
}

async function studio() {
  const found = await client.findAims();
  if (found.ok) {
    launchState.starting = false;
    launchState.error = "";
    return found;
  }
  if (process.env.AIMS_PANEL_PREVIEW === "1") return found;
  if (!launchState.starting) startAims();
  if (launchState.starting && Date.now() - launchState.startedAt < launch.START_TIMEOUT_MS) {
    return {
      ...found,
      ok: false,
      starting: true,
      message: launch.STARTING_MESSAGE,
    };
  }
  launchState.starting = false;
  if (launchState.error) return { ...found, starting: false, message: launchState.error };
  return found;
}

function normalizeModels(body) {
  const rows = (body && (body.models || body.items)) || [];
  return rows.map((row) => slots.normalizeModel(row));
}

function createWindow() {
  const previewLayout = process.env.AIMS_PANEL_LAYOUT;
  if (previewLayout === "horizontal" || previewLayout === "vertical" || previewLayout === "min") {
    windowState.layout = previewLayout;
  }
  const area = screen.getPrimaryDisplay().workArea;
  const bounds = layout.boundsForLayout(windowState.layout, area, windowState.bounds[windowState.layout]);
  mainWindow = new BrowserWindow({
    ...bounds,
    show: false,
    title: "AI Media Studio",
    frame: false,
    transparent: true,
    backgroundColor: "#00000000",
    hasShadow: false,
    alwaysOnTop: windowState.layout === "min" || windowState.pinned,
    resizable: windowState.layout !== "min",
    minimizable: false,
    maximizable: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: false,
    },
  });
  mainWindow.on("move", rememberBounds);
  mainWindow.on("resize", rememberBounds);
  mainWindow.once("ready-to-show", () => {
    placeWindow(windowState.layout);
    mainWindow.show();
  });
  mainWindow.loadFile(path.join(__dirname, "index.html"));
  if (process.env.AIMS_PANEL_SHOT || process.env.AIMS_PANEL_SMOKE === "1") {
    mainWindow.webContents.on("did-finish-load", () => {
      captureWhenReady(mainWindow).catch((err) => {
        console.log(`SMOKE_FAIL ${err && err.message ? err.message : err}`);
        app.exit(1);
      });
    });
  }
}

async function captureWhenReady(win) {
  const started = Date.now();
  while (Date.now() - started < 8000) {
    const ready = await win.webContents.executeJavaScript("document.body.dataset.ready || ''");
    if (ready === "1") break;
    await new Promise((resolve) => setTimeout(resolve, 150));
  }
  const text = await win.webContents.executeJavaScript("document.body.innerText");
  console.log(`SMOKE_TEXT ${JSON.stringify(text)}`);
  if (process.env.AIMS_PANEL_SHOT) {
    const image = await win.webContents.capturePage();
    fs.mkdirSync(path.dirname(process.env.AIMS_PANEL_SHOT), { recursive: true });
    fs.writeFileSync(process.env.AIMS_PANEL_SHOT, image.toPNG());
  }
  app.exit(0);
}

app.whenReady().then(() => {
  if (process.env.AIMS_PANEL_PREVIEW !== "1") loadState();
  if (process.env.AIMS_PANEL_LAYOUT) windowState.layout = process.env.AIMS_PANEL_LAYOUT;

  ipcMain.handle("aims:status", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    if (process.env.AIMS_PANEL_PREVIEW === "1") {
      const sample = preview.sample({
        layout: windowState.layout,
        generating: process.env.AIMS_PANEL_GENERATING === "1",
      });
      sample.pinned = windowState.pinned;
      sample.showCard = windowState.layout === "min";
      sample.panel_version = panelVersion.PANEL_VERSION;
      return sample;
    }
    const aims = await studio();
    const host = await ensureBridge();
    const spend = aims.spend && aims.spend.label ? aims.spend.label : "$0.00";
    return {
      aims,
      resolve: host,
      spend,
      layout: windowState.layout,
      pinned: windowState.pinned,
      panel_version: panelVersion.PANEL_VERSION,
      falHint: launch.falKeyMissing(aims) ? launch.FAL_KEY_HINT : "",
    };
  });

  ipcMain.handle("aims:refresh", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    if (!bridgeState.inside) {
      bridgeReady = null;
      resolveObj = null;
    }
    const aims = await studio();
    const host = bridgeState.inside && resolveObj ? await bridge.hostStatus(resolveObj) : await ensureBridge();
    if (host) bridgeState = host;
    return {
      aims,
      resolve: bridgeState,
      spend: aims.spend && aims.spend.label ? aims.spend.label : "$0.00",
      layout: windowState.layout,
      pinned: windowState.pinned,
      panel_version: panelVersion.PANEL_VERSION,
      falHint: launch.falKeyMissing(aims) ? launch.FAL_KEY_HINT : "",
    };
  });

  ipcMain.handle("aims:layout", async (event, next) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const target = next === "toggle" ? layout.nextLayout(windowState.layout) : next;
    if (target === "horizontal" || target === "vertical") {
      windowState.restoreLayout = target;
      windowState.layoutChosen = true;
      placeWindow(target);
    }
    return { layout: windowState.layout };
  });

  ipcMain.handle("aims:pin", async (event, pinned) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    windowState.pinned = !!pinned;
    mainWindow.setAlwaysOnTop(windowState.layout === "min" || windowState.pinned);
    saveState();
    return { pinned: windowState.pinned };
  });

  ipcMain.handle("aims:minimize", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    if (windowState.layout !== "min") windowState.restoreLayout = windowState.layout;
    minHovered = false;
    placeWindow("min");
    return { layout: "min" };
  });

  ipcMain.handle("aims:badge-hover", async (event, hovered) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    if (windowState.layout !== "min") return { layout: windowState.layout };
    minHovered = !!hovered;
    placeWindow("min");
    return { layout: "min", hovered: minHovered };
  });

  ipcMain.handle("aims:restore", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    minHovered = false;
    placeWindow(windowState.restoreLayout || "horizontal");
    return { layout: windowState.layout };
  });

  ipcMain.handle("aims:close", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    mainWindow.close();
  });

  ipcMain.handle("aims:advanced", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    const port = aims.port || 8000;
    markHandedOff();
    await shell.openExternal(`http://127.0.0.1:${port}/`);
    return { ok: true };
  });

  ipcMain.handle("aims:pull", async (event, mode) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const spec = typeof mode === "string" ? { mode, graded: true } : mode || {};
    const kind = spec.mode === "frame" ? "frame" : "selection";
    const graded = spec.graded !== false;
    const aims = await studio();
    if (!aims.ok) return { ok: false, message: aims.message };
    await ensureBridge();
    if (resolveObj) {
      if (kind === "frame") {
        const read = await bridge.playheadStill(resolveObj);
        if (!read.ok) return read;
        try {
          const saved = await client.ingest(aims.port, read.payload);
          if (saved.ok && read.note) saved.message = `${saved.message} ${read.note}`;
          if (saved.ok && read.payload) {
            saved.timecode = read.payload.timecode || "";
            saved.fps = read.payload.fps || null;
          }
          return saved;
        } finally {
          if (read.tempPath) bridge.cleanupTemp(read.tempPath);
        }
      }
      let gradedError = "";
      if (graded) {
        renderCancel = false;
        renderActive = true;
        try {
          const read = await bridge.gradedClip(resolveObj, {
            shouldCancel: () => renderCancel,
            onProgress: (info) => {
              if (mainWindow && mainWindow.webContents) {
                mainWindow.webContents.send("aims:pull-progress", info);
              }
            },
          });
          if (read.ok) {
            try {
              const saved = await client.ingest(aims.port, read.payload);
              if (saved.ok && read.note) saved.message = `${saved.message} ${read.note}`;
              return saved;
            } finally {
              if (read.tempDir) bridge.cleanupTemp(read.tempDir);
              else if (read.tempPath) bridge.cleanupTemp(read.tempPath);
            }
          }
          if (read.cancelled) return read;
          gradedError = read.message || "";
        } finally {
          renderActive = false;
        }
      }
      const read = await bridge.selectedClip(resolveObj);
      if (!read.ok) return gradedError ? { ok: false, message: gradedError } : read;
      const saved = await client.ingest(aims.port, read.payload);
      if (saved.ok && read.note) saved.message = `${saved.message} ${read.note}`;
      if (saved.ok && graded) {
        saved.message = `${saved.message} Used the source file because the graded clip render didn't finish.`;
      }
      return saved;
    }
    return client.pullFromResolve(aims.port, kind === "frame" ? "frame" : "selection");
  });

  ipcMain.handle("aims:cancel-render", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    if (renderActive) renderCancel = true;
    return { ok: true };
  });

  ipcMain.handle("aims:browse", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { ok: false, message: aims.message };
    const picked = await dialog.showOpenDialog(mainWindow, {
      title: "Add a source",
      properties: ["openFile"],
      filters: [{ name: "Media", extensions: ["png", "jpg", "jpeg", "webp", "mp4", "mov", "wav", "mp3"] }],
    });
    if (picked.canceled || !picked.filePaths[0]) return { ok: false, message: "" };
    return client.importLocalPath(aims.port, picked.filePaths[0]);
  });

  ipcMain.handle("aims:import-path", async (event, filePath) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { ok: false, message: aims.message };
    if (!filePath) return { ok: false, message: "Couldn't read that file." };
    return client.importLocalPath(aims.port, filePath);
  });

  ipcMain.handle("aims:import-bytes", async (event, payload) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { ok: false, message: aims.message };
    const bytes = payload && payload.bytes ? Buffer.from(payload.bytes) : null;
    if (!bytes || !bytes.length) return { ok: false, message: "The clipboard had no image." };
    return client.importBytes(aims.port, (payload && payload.name) || "paste.png", (payload && payload.mime) || "image/png", bytes);
  });

  ipcMain.handle("aims:models", async (event, query) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { models: [], default_id: "" };
    const source = query && query.sourceKind ? { kind: query.sourceKind } : null;
    const spec = tasks.catalogQuery(
      (query && query.task) || "image",
      source,
      query && query.audioKind,
      query && query.videoKind,
    );
    if (query && query.modality && spec.mode !== "tool") spec.modality = query.modality;
    if (spec.mode === "tool") {
      const requested = String((query && query.kind) || spec.kind || "all").toLowerCase();
      const kinds = requested === "image" || requested === "video" ? [requested] : ["image", "video"];
      const models = [];
      let default_id = "";
      for (const kind of kinds) {
        const response = await client.getJson(
          aims.port,
          `/tools?category=upscale&kind=${encodeURIComponent(kind)}`,
        );
        models.push(...normalizeModels(response.body));
        if (!default_id && response.body && response.body.default_id) {
          default_id = response.body.default_id;
        }
      }
      if (source && source.kind === "video") {
        const videoDefault = models.find((row) => row.kind === "video");
        if (videoDefault) default_id = videoDefault.id;
      }
      return { models, default_id };
    }
    const pathAndQuery = `/models?${client.queryString({ mode: spec.mode, modality: spec.modality })}`;
    const response = await client.getJson(aims.port, pathAndQuery);
    return {
      models: normalizeModels(response.body),
      default_id: response.body && response.body.default_id,
    };
  });

  ipcMain.handle("aims:estimate", async (event, query) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { cost: "" };
    if (query && query.mode === "tool") {
      const response = await client.getJson(
        aims.port,
        `/estimate?${client.queryString({
          mode: "tool",
          modality: "upscale",
          model_id: query.model_id,
          kind: query.kind,
          factor: query.factor,
          resolution: query.resolution,
        })}`,
      );
      return { cost: (response.body && response.body.cost) || "" };
    }
    const response = await client.getJson(aims.port, `/estimate?${client.queryString(query || {})}`);
    return { cost: (response.body && response.body.cost) || "" };
  });

  ipcMain.handle("aims:enhance", async (event, body) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { ok: false, error: aims.message };
    const response = await client.requestJson(`${clientPath(aims.port)}/enhance`, {
      method: "POST",
      body,
      timeoutMs: 60000,
    });
    return response.body || { ok: false, error: "Enhance failed." };
  });

  ipcMain.handle("aims:generate", async (event, payload) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { ok: false, error: aims.message };
    const settings = Object.assign({}, payload.settings || {}, payload.slots ? { slots: payload.slots } : {});
    const built = tasks.buildRequest(payload.task, payload.model, settings, payload.source);
    const url = `${clientPath(aims.port)}${built.route === "tool" ? "/tools" : "/generate"}`;
    try {
      const response = await client.requestJson(url, {
        method: "POST",
        body: built.body,
        timeoutMs: 600000,
        onRequest: (req) => {
          activeRequest = req;
        },
      });
      activeRequest = null;
      const body = response.body || {};
      if (response.status === 404 || response.status === 405) {
        return { ok: false, error: client.staleStudioMessage(aims.port) };
      }
      if (response.status >= 400 || body.ok === false) {
        const raw = body.error || body.detail || body.status || "Generate failed.";
        return { ok: false, error: falErrors.formatPanelError(raw) };
      }
      return {
        ok: true,
        message: body.status || "Done.",
        cost: body.cost || "",
        local_paths: body.local_paths || [],
        result_paths: body.result_paths || [],
      };
    } catch (err) {
      activeRequest = null;
      if (err && (err.message === "timed out" || String(err.message || "").includes("socket"))) {
        return { ok: false, cancelled: true };
      }
      return { ok: false, cancelled: true, error: "Stopped waiting." };
    }
  });

  ipcMain.handle("aims:cancel", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    if (activeRequest) activeRequest.destroy();
    activeRequest = null;
    if (renderActive) renderCancel = true;
    return { ok: true };
  });

  ipcMain.handle("aims:library", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { items: [] };
    const response = await client.getJson(aims.port, "/library?source=generated");
    return { items: (response.body && response.body.items) || [] };
  });

  ipcMain.handle("aims:send", async (event, payload) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { ok: false, message: aims.message };
    await ensureBridge();
    if (resolveObj) return bridge.sendToResolve(resolveObj, payload.path, payload.destination, payload.type);
    return client.sendFile(aims.port, {
      path: payload.path,
      destination: payload.destination,
      type: payload.type,
      clip_name: payload.clip_name,
    });
  });

  ipcMain.handle("aims:mask", async (event, dataUrl) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { ok: false, message: aims.message };
    const match = String(dataUrl || "").match(/^data:image\/png;base64,(.+)$/);
    if (!match) return { ok: false, message: "The mask didn't save." };
    const dest = path.join(os.tmpdir(), `aims-mask-${Date.now()}.png`);
    fs.writeFileSync(dest, Buffer.from(match[1], "base64"));
    const imported = await client.importLocalPath(aims.port, dest);
    return { ok: !!(imported.item && imported.item.path), path: imported.item && imported.item.path };
  });

  ipcMain.on("aims:move", (event, dx, dy) => {
    if (!senderOk(event) || !mainWindow) return;
    const [x, y] = mainWindow.getPosition();
    mainWindow.setPosition(Math.round(x + Number(dx || 0)), Math.round(y + Number(dy || 0)));
  });

  adoptExistingLock();
  createWindow();
  studio().catch(() => {});
});

function clientPath(port) {
  return `http://127.0.0.1:${port}`;
}

app.on("window-all-closed", () => {
  app.quit();
});

app.on("will-quit", () => {
  stopOwnedServer();
});
