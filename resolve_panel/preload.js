"use strict";

const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("aims", {
  status: () => ipcRenderer.invoke("aims:status"),
  pull: (mode) => ipcRenderer.invoke("aims:pull", mode),
  sendLatest: () => ipcRenderer.invoke("aims:send-latest"),
});
