"use strict";
const electron = require("electron");
electron.contextBridge.exposeInMainWorld("electronAPI", {
  // Notifications
  showNotification: (options) => electron.ipcRenderer.invoke("show-notification", options),
  // File dialogs
  showSaveDialog: (options) => electron.ipcRenderer.invoke("show-save-dialog", options),
  showOpenDialog: (options) => electron.ipcRenderer.invoke("show-open-dialog", options),
  // App info
  getAppVersion: () => electron.ipcRenderer.invoke("get-app-version"),
  // External links
  openExternal: (url) => electron.ipcRenderer.invoke("open-external", url),
  // Listeners
  onMainProcessMessage: (callback) => electron.ipcRenderer.on("main-process-message", (_, message) => callback(message)),
  removeAllListeners: (channel) => electron.ipcRenderer.removeAllListeners(channel)
});
