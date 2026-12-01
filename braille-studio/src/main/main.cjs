const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { copyFile, writeFile } = require('node:fs/promises');
const { app, BrowserWindow, ipcMain, dialog } = require('electron');
const { BrailleDevice } = require('./device.cjs');

const indexPath = path.resolve(__dirname, '../../dist/index.html');
const localURL = pathToFileURL(indexPath).href;
const devURL = process.env.STUDIO_DEV_URL;
if (devURL) {
  const url = new URL(devURL);
  if (url.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(url.hostname) || url.username || url.password)
    throw new Error('STUDIO_DEV_URL must be a local development URL.');
}
const device = new BrailleDevice();
let window = null, quitting = false;
function allowedURL(value) {
  try {
    const url = new URL(value);
    return devURL ? url.origin === new URL(devURL).origin : url.href.split('#')[0] === localURL;
  } catch { return false; }
}
function validateSender(event) {
  if (!window || event.sender !== window.webContents || event.senderFrame !== window.webContents.mainFrame || !allowedURL(event.senderFrame.url))
    throw new Error('Untrusted IPC sender.');
}
async function saveArtifact(options) {
  if (!options || typeof options !== 'object' || Array.isArray(options))
    throw new Error('Invalid artifact request.');
  const keys = Object.keys(options);
  const holder = options.kind === 'holder-pack' && keys.length === 1 && keys[0] === 'kind';
  const data = options.kind === 'braille-data' && keys.length === 2 && keys.includes('kind') && keys.includes('text') &&
    typeof options.text === 'string' && Buffer.byteLength(options.text, 'utf8') <= 200 * 1024;
  if (!holder && !data) throw new Error('Choose holder-pack or braille-data with at most200KB of UTF-8 text.');
  const text = data ? options.text : null;
  const selected = await dialog.showSaveDialog(window, {
    title: holder ? 'A4 고정틀 파일 저장' : '점자 데이터 저장',
    defaultPath: holder ? 'A4_holder_print_pack.zip' : 'braille-data.json',
    filters: holder ? [{ name: 'ZIP 압축 파일', extensions: ['zip'] }] : [{ name: 'JSON 데이터', extensions: ['json'] }],
  });
  if (selected.canceled || !selected.filePath) return false;
  if (holder) await copyFile(path.resolve(__dirname, '../../dist/holder/A4_holder_print_pack.zip'), selected.filePath);
  else await writeFile(selected.filePath, text, 'utf8');
  return true;
}
for (const [channel, action] of [
  ['braille:list-ports', () => device.listPorts()],
  ['braille:connect', path => device.connect(path)],
  ['braille:disconnect', () => device.disconnect()],
  ['braille:print-cell', options => device.printCell(options)],
  ['braille:stop', () => device.stop()],
  ['braille:save-artifact', options => saveArtifact(options)],
]) ipcMain.handle(channel, (event, argument) => { validateSender(event);return action(argument); });

device.on('event', event => {
  if (window && !window.isDestroyed() && !window.webContents.isDestroyed())
    window.webContents.send('braille:event', event);
});
function createWindow() {
  window = new BrowserWindow({
    title: 'Braille Studio', width: 1360, height: 940, minWidth: 1280, minHeight: 800,
    backgroundColor: '#f1f3f5', autoHideMenuBar: true,
    webPreferences: { preload: path.join(__dirname, 'preload.cjs'), contextIsolation: true, sandbox: true, nodeIntegration: false },
  });
  window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  window.webContents.on('will-navigate', event => { if (!allowedURL(event.url)) event.preventDefault(); });
  window.webContents.session.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
  window.on('closed', () => { window = null;void device.disconnect(); });
  if (devURL) void window.loadURL(devURL);else void window.loadFile(indexPath);
}
app.whenReady().then(createWindow);
app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
app.on('before-quit', event => {
  if (quitting) return;
  event.preventDefault();quitting = true;
  const timeout = setTimeout(() => app.exit(0), 1500);
  device.disconnect().finally(() => { clearTimeout(timeout);app.quit(); });
});
