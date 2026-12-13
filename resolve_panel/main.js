"use strict";

const { app, BrowserWindow, ipcMain } = require("electron");
const path = require("path");
const client = require("./lib/aims_client");

const PLUGIN_ID = "com.aims.studio.panel";

let mainWindow = null;
let resolveBridge = {
  inside: false,
  detail: "Resolve: this window is not inside Resolve.",
};
let bridgeReady = null;
let sessionLink = null;

function asPromise(value) {
  if (value && typeof value.then === "function") return value;
  return Promise.resolve(value);
}

async function describeResolve(resolveObj, moduleVersion) {
  let product = "";
  let version = "";
  try {
    if (resolveObj && typeof resolveObj.GetProductName === "function") {
      product = String((await asPromise(resolveObj.GetProductName())) || "");
    }
    if (resolveObj && typeof resolveObj.GetVersionString === "function") {
      version = String((await asPromise(resolveObj.GetVersionString())) || "");
    }
  } catch (err) {
    product = "";
    version = "";
  }
  const label = [product, version].filter(Boolean).join(" ");
  const moduleNote = moduleVersion ? ` Link module ${moduleVersion}.` : "";
  if (label) return `Resolve: connected (${label}).${moduleNote}`;
  return `Resolve: connected.${moduleNote}`;
}

function loadResolveBridge() {
  let WorkflowIntegration;
  try {
    WorkflowIntegration = require("./WorkflowIntegration.node");
  } catch (err) {
    const missing = err && err.code === "MODULE_NOT_FOUND";
    return Promise.resolve({
      inside: false,
      detail: missing
        ? "Resolve: this window is not inside Resolve."
        : "Resolve: the Resolve link file is here, but it didn't load. Reinstall the panel from this Resolve version.",
    });
  }

  return (async () => {
    let moduleVersion = "";
    try {
      if (typeof WorkflowIntegration.GetInfo === "function") {
        const info = await asPromise(WorkflowIntegration.GetInfo());
        if (info && info.version) moduleVersion = String(info.version);
      }
    } catch (err) {
      moduleVersion = "";
    }

    let initialized = false;
    let resolveObj = null;
    try {
      if (typeof WorkflowIntegration.InitializePromise === "function") {
        initialized = !!(await asPromise(WorkflowIntegration.InitializePromise(PLUGIN_ID)));
        if (initialized && typeof WorkflowIntegration.GetResolvePromise === "function") {
          resolveObj = await asPromise(WorkflowIntegration.GetResolvePromise());
        } else if (initialized && typeof WorkflowIntegration.GetResolve === "function") {
          resolveObj = await asPromise(WorkflowIntegration.GetResolve());
        }
      } else if (typeof WorkflowIntegration.Initialize === "function") {
        initialized = !!WorkflowIntegration.Initialize(PLUGIN_ID);
        if (initialized) resolveObj = WorkflowIntegration.GetResolve();
      }
    } catch (err) {
      initialized = false;
      resolveObj = null;
    }

    const cleanup = () => {
      try {
        WorkflowIntegration.CleanUp();
      } catch (err) {
        // Resolve may already be gone.
      }
    };

    if (initialized && typeof WorkflowIntegration.SetAPITimeout === "function") {
      try {
        WorkflowIntegration.SetAPITimeout(20);
      } catch (err) {
        // A missing timeout must not stop the panel from opening.
      }
    }

    if (!resolveObj) {
      if (initialized) cleanup();
      return {
        inside: false,
        detail: "Resolve: the panel loaded, but Resolve didn't connect.",
      };
    }
    app.on("will-quit", cleanup);
    return {
      inside: true,
      detail: await describeResolve(resolveObj, moduleVersion),
    };
  })();
}

function createWindow() {
  mainWindow = new BrowserWindow({
    title: "AI Media Studio",
    width: 440,
    height: 560,
    show: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  mainWindow.removeMenu();
  mainWindow.webContents.on("will-navigate", (event) => event.preventDefault());
  mainWindow.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  mainWindow.loadFile(path.join(__dirname, "index.html"));

  // Test machines set this to print the window text and quit. Resolve does not.
  if (process.env.AIMS_PANEL_SMOKE === "1") {
    mainWindow.webContents.on("did-finish-load", () => {
      runSmoke(mainWindow).catch((err) => {
        console.log(`SMOKE_FAIL ${err && err.message ? err.message : err}`);
        app.exit(1);
      });
    });
  }
}

async function runSmoke(win) {
  const started = Date.now();
  let text = "";
  while (Date.now() - started < 8000) {
    text = await win.webContents.executeJavaScript("document.body.innerText");
    if (text && text.indexOf("Checking") === -1) break;
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  console.log(`SMOKE_TEXT ${JSON.stringify(text)}`);
  const click = process.env.AIMS_PANEL_SMOKE_CLICK || "";
  if (click === "pull" || click === "frame" || click === "send") {
    const id = click === "frame" ? "pull-frame" : click === "send" ? "send" : "pull-clip";
    await win.webContents.executeJavaScript(
      `document.getElementById(${JSON.stringify(id)}).click()`,
    );
    const waitUntil = Date.now() + 20000;
    let next = text;
    while (Date.now() < waitUntil) {
      await new Promise((resolve) => setTimeout(resolve, 250));
      next = await win.webContents.executeJavaScript("document.body.innerText");
      if (next !== text && next.indexOf("Working") === -1) break;
    }
    console.log(`SMOKE_AFTER ${JSON.stringify(next)}`);
  }
  if (process.env.AIMS_PANEL_SHOT) {
    const fs = require("fs");
    const image = await win.webContents.capturePage();
    fs.writeFileSync(process.env.AIMS_PANEL_SHOT, image.toPNG());
  }
  app.exit(0);
}

function senderIsPanel(event) {
  return !!(
    mainWindow &&
    event &&
    event.senderFrame &&
    event.senderFrame === mainWindow.webContents.mainFrame
  );
}

async function statusPayload() {
  if (!bridgeReady) bridgeReady = loadResolveBridge();
  resolveBridge = await bridgeReady;
  const aims = await client.findAims();
  let latest = null;
  if (aims.ok && aims.port) {
    const found = await client.latestResult(aims.port);
    if (found.ok && found.item) latest = found.item;
  }
  return { aims, resolve: resolveBridge, latest };
}

app.whenReady().then(() => {
  ipcMain.handle("aims:status", async (event) => {
    if (!senderIsPanel(event)) throw new Error("Unknown window");
    return statusPayload();
  });

  ipcMain.handle("aims:pull", async (event, mode) => {
    if (!senderIsPanel(event)) throw new Error("Unknown window");
    const aims = await client.findAims();
    if (!aims.ok || !aims.port) return { ok: false, message: aims.message };
    const result = await client.pullFromResolve(aims.port, mode);
    if (result.ok && result.link) sessionLink = result.link;
    if (result.ok) {
      const where =
        " It's in the Library under Uploads. Open Library in the AI Media Studio window to see it. It does not jump onto a card by itself.";
      result.message = `${result.message}${where}`;
    }
    return result;
  });

  ipcMain.handle("aims:send-latest", async (event) => {
    if (!senderIsPanel(event)) throw new Error("Unknown window");
    const aims = await client.findAims();
    if (!aims.ok || !aims.port) return { ok: false, message: aims.message };
    return client.sendLatest(aims.port, sessionLink);
  });

  createWindow();
});

app.on("window-all-closed", () => {
  app.quit();
});
