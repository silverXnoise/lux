// Draws the projector's picture with the GPU, in a hidden window, and pipes it
// to ffmpeg. Run by content.py, with Beam's copy of Electron.
process.env.ELECTRON_DISABLE_SECURITY_WARNINGS = '1';
const { app, BrowserWindow } = require('electron');
const path = require('path');

if (process.type !== 'renderer') {
  app.commandLine.appendSwitch('force_high_performance_gpu');
  app.commandLine.appendSwitch('disable-background-timer-throttling');
  app.whenReady().then(() => {
    const win = new BrowserWindow({
      show: false,
      webPreferences: { nodeIntegration: true, contextIsolation: false, backgroundThrottling: false },
    });
    win.webContents.on('console-message', (e) => console.log(e.message));
    win.webContents.on('render-process-gone', () => app.exit(1));
    const { ipcMain } = require('electron');
    ipcMain.on('done', (e, code) => app.exit(code));
    win.loadURL('data:text/html,<body></body>');
    win.webContents.once('did-finish-load', () => {
      const file = JSON.stringify(path.join(__dirname, 'render_page.js'));
      win.webContents.executeJavaScript(`require(${file})(${JSON.stringify(process.argv[2])})`)
        .catch((e) => { console.log(String(e)); app.exit(1); });
    });
  });
}
