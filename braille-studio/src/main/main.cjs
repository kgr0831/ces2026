const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { copyFile, writeFile } = require('node:fs/promises');
const { app, BrowserWindow, ipcMain, dialog, session } = require('electron');

const indexPath = path.resolve(__dirname, '../../dist/index.html');
const localURL = pathToFileURL(indexPath).href;
const devURL = process.env.STUDIO_DEV_URL;
if (devURL) {
  const url = new URL(devURL);
  if (url.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(url.hostname) || url.username || url.password)
    throw new Error('STUDIO_DEV_URL must be a local development URL.');
}
let window = null;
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
ipcMain.handle('braille:save-artifact', (event, options) => { validateSender(event);return saveArtifact(options); });

// 브라우저는 포트 고르는 창을 스스로 띄우지만 Electron은 앱이 띄워야 한다.
function setupSerial() {
  const serial = session.defaultSession;
  serial.setPermissionCheckHandler((_contents, permission) => permission === 'serial');
  serial.setDevicePermissionHandler(details => details.deviceType === 'serial');
  serial.on('select-serial-port', async (event, ports, _contents, callback) => {
    event.preventDefault();
    if (!ports.length) {
      await dialog.showMessageBox(window, { type: 'info', message: 'Arduino Uno를 찾지 못했습니다.', detail: 'USB 선을 꽂고 다시 [장치 연결]을 누르세요.' });
      return callback('');
    }
    if (ports.length === 1) return callback(ports[0].portId);
    const { response } = await dialog.showMessageBox(window, {
      message: 'Arduino Uno 포트를 고르세요.', cancelId: ports.length,
      buttons: [...ports.map(p => [p.portName, p.displayName].filter(Boolean).join(' · ')), '취소'],
    });
    callback(ports[response]?.portId ?? '');
  });
}
function createWindow() {
  window = new BrowserWindow({
    title: 'Braille Studio', width: 1360, height: 940, minWidth: 1280, minHeight: 800,
    backgroundColor: '#f1f3f5', autoHideMenuBar: true,
    webPreferences: { preload: path.join(__dirname, 'preload.cjs'), contextIsolation: true, sandbox: true, nodeIntegration: false },
  });
  window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  window.webContents.on('will-navigate', event => { if (!allowedURL(event.url)) event.preventDefault(); });
  window.webContents.session.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
  window.on('closed', () => { window = null; });
  if (devURL) void window.loadURL(devURL);else void window.loadFile(indexPath);
}
app.whenReady().then(() => { setupSerial();createWindow(); });
app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
