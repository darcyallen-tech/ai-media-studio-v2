"use strict";

const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("aims", {
  status: () => ipcRenderer.invoke("aims:status"),
  setLayout: (layout) => ipcRenderer.invoke("aims:layout", layout),
  setPinned: (pinned) => ipcRenderer.invoke("aims:pin", pinned),
  minimize: () => ipcRenderer.invoke("aims:minimize"),
  restore: () => ipcRenderer.invoke("aims:restore"),
  close: () => ipcRenderer.invoke("aims:close"),
  advanced: () => ipcRenderer.invoke("aims:advanced"),
  pull: (mode) => ipcRenderer.invoke("aims:pull", mode),
  browse: () => ipcRenderer.invoke("aims:browse"),
  models: (query) => ipcRenderer.invoke("aims:models", query),
  estimate: (query) => ipcRenderer.invoke("aims:estimate", query),
  enhance: (body) => ipcRenderer.invoke("aims:enhance", body),
  generate: (body) => ipcRenderer.invoke("aims:generate", body),
  cancel: () => ipcRenderer.invoke("aims:cancel"),
  library: () => ipcRenderer.invoke("aims:library"),
  send: (body) => ipcRenderer.invoke("aims:send", body),
  saveMask: (dataUrl) => ipcRenderer.invoke("aims:mask", dataUrl),
  moveBy: (dx, dy) => ipcRenderer.send("aims:move", dx, dy),
  onLayout: (fn) => {
    ipcRenderer.on("aims:layout-changed", (_event, payload) => fn(payload));
  },
});
