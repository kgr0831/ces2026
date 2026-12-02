const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('studioDesktop', Object.freeze({
  saveArtifact: options => ipcRenderer.invoke('braille:save-artifact', options),
}));
