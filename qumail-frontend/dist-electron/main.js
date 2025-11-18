"use strict";
const electron = require("electron");
const node_path = require("node:path");
process.env.DIST = node_path.join(__dirname, "../dist");
process.env.VITE_PUBLIC = electron.app.isPackaged ? process.env.DIST : node_path.join(process.env.DIST, "../public");
let win;
const VITE_DEV_SERVER_URL = process.env["VITE_DEV_SERVER_URL"];
function createWindow() {
  win = new electron.BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 1200,
    minHeight: 700,
    icon: node_path.join(process.env.VITE_PUBLIC, "icon.png"),
    titleBarStyle: "hiddenInset",
    webPreferences: {
      preload: node_path.join(__dirname, "preload.js"),
      nodeIntegration: false,
      contextIsolation: true,
      enableRemoteModule: false,
      webSecurity: true
    },
    show: false
    // Don't show until ready
  });
  win.once("ready-to-show", () => {
    win == null ? void 0 : win.show();
    if (process.env.NODE_ENV === "development") {
      win == null ? void 0 : win.webContents.openDevTools();
    }
  });
  win.webContents.on("did-finish-load", () => {
    win == null ? void 0 : win.webContents.send("main-process-message", (/* @__PURE__ */ new Date()).toLocaleString());
  });
  if (VITE_DEV_SERVER_URL) {
    win.loadURL(VITE_DEV_SERVER_URL);
  } else {
    win.loadFile(node_path.join(process.env.DIST, "index.html"));
  }
  win.webContents.setWindowOpenHandler(({ url }) => {
    electron.shell.openExternal(url);
    return { action: "deny" };
  });
}
electron.app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    electron.app.quit();
    win = null;
  }
});
electron.app.on("activate", () => {
  if (electron.BrowserWindow.getAllWindows().length === 0) {
    createWindow();
  }
});
electron.app.whenReady().then(() => {
  createWindow();
});
electron.ipcMain.handle("show-notification", (_, { title, body, silent = false }) => {
  if (electron.Notification.isSupported()) {
    const notification = new electron.Notification({
      title,
      body,
      silent,
      icon: node_path.join(process.env.VITE_PUBLIC, "icon.png")
    });
    notification.show();
    return true;
  }
  return false;
});
electron.ipcMain.handle("show-save-dialog", async (_, options) => {
  if (!win) return { canceled: true };
  const result = await electron.dialog.showSaveDialog(win, {
    title: "Save Email Attachment",
    defaultPath: options.defaultPath || "download",
    filters: options.filters || [
      { name: "All Files", extensions: ["*"] }
    ],
    ...options
  });
  return result;
});
electron.ipcMain.handle("show-open-dialog", async (_, options) => {
  if (!win) return { canceled: true };
  const result = await electron.dialog.showOpenDialog(win, {
    title: "Select Files to Attach",
    properties: ["openFile", "multiSelections"],
    filters: [
      { name: "All Files", extensions: ["*"] },
      { name: "Images", extensions: ["jpg", "jpeg", "png", "gif", "bmp"] },
      { name: "Documents", extensions: ["pdf", "doc", "docx", "txt", "rtf"] },
      { name: "Archives", extensions: ["zip", "rar", "7z", "tar", "gz"] }
    ],
    ...options
  });
  return result;
});
electron.ipcMain.handle("get-app-version", () => {
  return electron.app.getVersion();
});
electron.ipcMain.handle("open-external", (_, url) => {
  electron.shell.openExternal(url);
});
electron.app.on("web-contents-created", (_, contents) => {
  contents.on("new-window", (navigationEvent) => {
    navigationEvent.preventDefault();
  });
});
