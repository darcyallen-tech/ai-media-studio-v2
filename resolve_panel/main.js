"use strict";

const { app, BrowserWindow, ipcMain, dialog, shell, screen } = require("electron");
const fs = require("fs");
const os = require("os");
const path = require("path");
const client = require("./lib/aims_client");
const layout = require("./lib/layout");
const tasks = require("./lib/tasks");
const bridge = require("./lib/resolve_bridge");
const preview = require("./lib/preview");

const PLUGIN_ID = "com.aims.studio.panel";

let mainWindow = null;
let resolveObj = null;
let bridgeState = {
  inside: false,
  detail: "Resolve offline",
};
let bridgeReady = null;
let activeRequest = null;
let windowState = {
  layout: "horizontal",
  pinned: false,
  restoreLayout: "horizontal",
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

function applyBounds(nextLayout) {
  const area = workArea();
  const saved = windowState.bounds[nextLayout];
  const bounds = layout.clampBounds(saved || layout.defaultBounds(nextLayout, area), area);
  mainWindow.setBounds(bounds);
  const onTop = nextLayout === "min" || windowState.pinned;
  mainWindow.setAlwaysOnTop(onTop);
  mainWindow.setResizable(nextLayout !== "min");
  windowState.layout = nextLayout;
  saveState();
  if (mainWindow.webContents) {
    mainWindow.webContents.send("aims:layout-changed", {
      layout: nextLayout,
      pinned: windowState.pinned,
      showCard: nextLayout === "min" && process.env.AIMS_PANEL_PREVIEW === "1",
    });
  }
}

function rememberBounds() {
  if (!mainWindow) return;
  const bounds = mainWindow.getBounds();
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

async function studio() {
  return client.findAims();
}

function normalizeModels(body) {
  const rows = (body && (body.models || body.items)) || [];
  return rows.map((row) => ({
    id: row.id,
    label: row.label,
    endpoint: row.endpoint || "",
    aspect_choices: row.aspect_choices || [],
    resolution_choices: row.resolution_choices || row.factor_choices || [],
    duration_enum: row.duration_enum || [],
    default_aspect: row.default_aspect || "",
    default_resolution: row.default_resolution || row.default_factor || "",
    default_duration: row.default_duration || "",
    default_factor: row.default_factor || "",
    supports_audio: !!row.supports_audio,
    supports_mask: !!row.supports_mask,
    kind: row.kind || "",
    notes: row.notes || "",
  }));
}

function createWindow() {
  const previewLayout = process.env.AIMS_PANEL_LAYOUT;
  if (previewLayout) windowState.layout = previewLayout;
  const initial = layout.defaultBounds(windowState.layout, screen.getPrimaryDisplay().workArea);
  const bounds = layout.clampBounds(windowState.bounds[windowState.layout] || initial, screen.getPrimaryDisplay().workArea);
  mainWindow = new BrowserWindow({
    ...bounds,
    title: "AI Media Studio",
    frame: false,
    transparent: true,
    backgroundColor: "#00000000",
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
      return sample;
    }
    const aims = await studio();
    const host = await ensureBridge();
    const spend = aims.spend && aims.spend.label ? aims.spend.label : "$0.00";
    return { aims, resolve: host, spend, layout: windowState.layout, pinned: windowState.pinned };
  });

  ipcMain.handle("aims:layout", async (event, next) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    if (next === "horizontal" || next === "vertical") {
      windowState.restoreLayout = next;
      applyBounds(next);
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
    applyBounds("min");
    return { layout: "min" };
  });

  ipcMain.handle("aims:restore", async (event) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    applyBounds(windowState.restoreLayout || "horizontal");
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
    await shell.openExternal(`http://127.0.0.1:${port}/`);
    return { ok: true };
  });

  ipcMain.handle("aims:pull", async (event, mode) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { ok: false, message: aims.message };
    await ensureBridge();
    if (resolveObj) {
      if (mode === "frame") {
        const dest = path.join(os.tmpdir(), `aims-frame-${Date.now()}.png`);
        const read = await bridge.playheadStill(resolveObj, dest);
        if (!read.ok) return read;
        return client.ingest(aims.port, read.payload);
      }
      const read = await bridge.selectedClip(resolveObj);
      if (!read.ok) return read;
      const saved = await client.ingest(aims.port, read.payload);
      if (saved.ok && read.note) saved.message = `${saved.message} ${read.note}`;
      return saved;
    }
    return client.pullFromResolve(aims.port, mode === "frame" ? "frame" : "selection");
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

  ipcMain.handle("aims:models", async (event, query) => {
    if (!senderOk(event)) throw new Error("Unknown window");
    const aims = await studio();
    if (!aims.ok) return { models: [], default_id: "" };
    const source = query && query.sourceKind ? { kind: query.sourceKind } : null;
    const spec = tasks.catalogQuery((query && query.task) || "image", source, query && query.audioKind);
    const pathAndQuery =
      spec.mode === "tool"
        ? `/tools?category=upscale&kind=${encodeURIComponent(spec.kind || "image")}`
        : `/models?${client.queryString({ mode: spec.mode, modality: spec.modality })}`;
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
    const built = tasks.buildRequest(payload.task, payload.model, payload.settings, payload.source);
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
      if (response.status >= 400 || body.ok === false) {
        return { ok: false, error: body.error || body.detail || body.status || "Generate failed." };
      }
      return { ok: true, message: body.status || "Done.", cost: body.cost || "", paths: body.local_paths || body.result_paths || [] };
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
    if (resolveObj) return bridge.sendToResolve(resolveObj, payload.path, payload.destination);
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

  createWindow();
});

function clientPath(port) {
  return `http://127.0.0.1:${port}`;
}

app.on("window-all-closed", () => {
  app.quit();
});
