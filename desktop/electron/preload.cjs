// Exposes a small, fixed bridge to the React app. No Node APIs reach the page.
const { contextBridge, ipcRenderer } = require("electron");

const config = ipcRenderer.sendSync("studio:config");

contextBridge.exposeInMainWorld("studio", {
  isElectron: true,
  token: config.token,
  version: config.version,
  openPath: (target) => ipcRenderer.invoke("studio:open-path", String(target)),
  openExternal: (url) => ipcRenderer.invoke("studio:open-external", String(url)),
  restart: () => ipcRenderer.invoke("studio:restart"),
  pickPdf: (suggestedName) => ipcRenderer.invoke("studio:pick-pdf", String(suggestedName || "")),
});
