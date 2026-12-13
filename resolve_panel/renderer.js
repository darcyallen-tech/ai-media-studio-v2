"use strict";

const aimsStatus = document.getElementById("aims-status");
const resolveStatus = document.getElementById("resolve-status");
const latestLine = document.getElementById("latest");
const log = document.getElementById("log");
const refreshButton = document.getElementById("refresh");
const pullClipButton = document.getElementById("pull-clip");
const pullFrameButton = document.getElementById("pull-frame");
const sendButton = document.getElementById("send");

let busy = false;
let connected = false;

function setBusy(next) {
  busy = next;
  refreshButton.disabled = next;
  const locked = next || !connected;
  pullClipButton.disabled = locked;
  pullFrameButton.disabled = locked;
  sendButton.disabled = locked;
}

function showStatus(payload) {
  const aims = payload && payload.aims ? payload.aims : null;
  const resolve = payload && payload.resolve ? payload.resolve : null;
  const latest = payload && payload.latest ? payload.latest : null;
  connected = !!(aims && aims.ok);
  aimsStatus.textContent = aims && aims.message ? aims.message : "AI Media Studio isn't running.";
  resolveStatus.textContent =
    resolve && resolve.detail ? resolve.detail : "Resolve: this window is not inside Resolve.";
  latestLine.textContent = latest && latest.name ? `Latest result: ${latest.name}` : "Latest result: none yet.";
  setBusy(busy);
}

async function refresh() {
  if (!window.aims) {
    aimsStatus.textContent = "Open this panel from Resolve's Workspace menu.";
    resolveStatus.textContent = "Resolve: this page was opened on its own.";
    latestLine.textContent = "Latest result: none yet.";
    return;
  }
  setBusy(true);
  try {
    showStatus(await window.aims.status());
  } catch (err) {
    aimsStatus.textContent = "Couldn't check AI Media Studio.";
    log.textContent = err && err.message ? err.message : "Status check failed.";
  } finally {
    setBusy(false);
  }
}

async function runAction(work) {
  if (busy || !connected) return;
  setBusy(true);
  log.textContent = "Working…";
  try {
    const result = await work();
    log.textContent = result && result.message ? result.message : "Done.";
    showStatus(await window.aims.status());
  } catch (err) {
    log.textContent = err && err.message ? err.message : "That didn't work.";
  } finally {
    setBusy(false);
  }
}

refreshButton.addEventListener("click", () => {
  refresh();
});

pullClipButton.addEventListener("click", () => {
  runAction(() => window.aims.pull("selection"));
});

pullFrameButton.addEventListener("click", () => {
  runAction(() => window.aims.pull("frame"));
});

sendButton.addEventListener("click", () => {
  runAction(() => window.aims.sendLatest());
});

refresh();
