const { app, BrowserWindow, shell, Menu, session } = require('electron');
const path = require('path');

// La pantalla del panel se carga desde internet para que cada cambio llegue solo.
// Sin internet, abre la copia que viene dentro del programa.
const REMOTE_URL = 'https://lloammes81.github.io/HOS-TRACKER/admin/';
const LOCAL_FILE = path.join(__dirname, 'index.html');

if (!app.requestSingleInstanceLock()) { app.quit(); }

let win;
function isOwn(url) { return url.startsWith(REMOTE_URL) || url.startsWith('file://'); }
function createWindow() {
  win = new BrowserWindow({
    width: 1440, height: 900, minWidth: 1000, minHeight: 640,
    title: 'HOS Tracker Admin', backgroundColor: '#f6f7f9',
    icon: path.join(__dirname, 'build', 'icon.png'),
    autoHideMenuBar: true, show: false,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true }
  });
  Menu.setApplicationMenu(null);
  // Siempre pide la versión más nueva del panel: sin caché y con marca de tiempo.
  let onLocal = false, retry = null;
  const loadRemote = () => {
    onLocal = false;
    win.loadURL(REMOTE_URL + '?v=' + Date.now(), { extraHeaders: 'pragma: no-cache\ncache-control: no-cache\n' });
  };
  const loadLocal = () => {
    if (onLocal) return;
    onLocal = true;
    win.loadFile(LOCAL_FILE);
    // Sin internet: vuelve a intentar la versión en línea cada 30 segundos.
    clearInterval(retry);
    retry = setInterval(() => {
      require('https').get(REMOTE_URL, r => { r.resume(); if (r.statusCode === 200) { clearInterval(retry); loadRemote(); } }).on('error', () => {});
    }, 30000);
  };
  win.webContents.on('did-fail-load', (e, code, desc, url, isMain) => { if (isMain && code !== -3 && !url.startsWith('file://')) loadLocal(); });
  session.defaultSession.clearCache().finally(loadRemote);
  win.reloadPanel = loadRemote;
  win.once('ready-to-show', () => { win.maximize(); win.show(); });
  setTimeout(() => { if (!win.isVisible()) { win.maximize(); win.show(); } }, 4000);
  win.webContents.setWindowOpenHandler(({ url }) => { shell.openExternal(url); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e, url) => { if (!isOwn(url)) { e.preventDefault(); shell.openExternal(url); } });
  win.webContents.on('page-title-updated', e => e.preventDefault());
  // Ctrl+R o F5 recargan para traer la última versión sin cerrar el programa.
  win.webContents.on('before-input-event', (e, input) => {
    if ((input.key === 'F5') || (input.control && input.key.toLowerCase() === 'r')) { e.preventDefault(); session.defaultSession.clearCache().finally(() => win.reloadPanel()); }
  });
}
app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
app.whenReady().then(createWindow);
app.on('window-all-closed', () => app.quit());
