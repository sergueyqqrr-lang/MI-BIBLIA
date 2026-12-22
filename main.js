const { app, BrowserWindow, Menu } = require('electron');
const path = require('path');
function create() {
  const w = new BrowserWindow({ width: 1100, height: 760, minWidth: 420, minHeight: 500, title: 'Biblia en voz alta', icon: path.join(__dirname, 'biblia.ico'), backgroundColor: '#0f161c', autoHideMenuBar: true, webPreferences: { contextIsolation: true } });
  Menu.setApplicationMenu(null);
  w.loadFile(path.join(__dirname, 'index.html'));
}
app.whenReady().then(create);
app.on('window-all-closed', () => app.quit());
