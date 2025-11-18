import { contextBridge, ipcRenderer } from 'electron'

// Expose protected methods that allow the renderer process to use
// the ipcRenderer without exposing the entire object
contextBridge.exposeInMainWorld('electronAPI', {
  // Notifications
  showNotification: (options: { title: string; body: string; silent?: boolean }) =>
    ipcRenderer.invoke('show-notification', options),

  // File dialogs
  showSaveDialog: (options?: any) =>
    ipcRenderer.invoke('show-save-dialog', options),
  
  showOpenDialog: (options?: any) =>
    ipcRenderer.invoke('show-open-dialog', options),

  // App info
  getAppVersion: () =>
    ipcRenderer.invoke('get-app-version'),

  // External links
  openExternal: (url: string) =>
    ipcRenderer.invoke('open-external', url),

  // Listeners
  onMainProcessMessage: (callback: (message: string) => void) =>
    ipcRenderer.on('main-process-message', (_, message) => callback(message)),

  removeAllListeners: (channel: string) =>
    ipcRenderer.removeAllListeners(channel),
})
