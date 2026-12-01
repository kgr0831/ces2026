const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('brailleDevice', Object.freeze({
  listPorts: () => ipcRenderer.invoke('braille:list-ports'),
  connect: path => ipcRenderer.invoke('braille:connect', path),
  disconnect: () => ipcRenderer.invoke('braille:disconnect'),
  printCell: options => ipcRenderer.invoke('braille:print-cell', options),
  stop: () => ipcRenderer.invoke('braille:stop'),
  saveArtifact: options => ipcRenderer.invoke('braille:save-artifact', options),
  onEvent: callback => {
    if (typeof callback !== 'function') throw new TypeError('Expected a callback.');
    const listener = (_event, value) => callback(value);
    ipcRenderer.on('braille:event', listener);
    return () => ipcRenderer.removeListener('braille:event', listener);
  },
}));
