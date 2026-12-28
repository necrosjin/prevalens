// Electron main process.
// Starts the Python backend (thesis_studio.server) with a fresh token, waits for it to report its
// port, opens the window on it, and stops the backend when the window closes.
const { app, BrowserWindow, Menu, dialog, ipcMain, nativeTheme, shell } = require("electron");
const { spawn } = require("child_process");
const crypto = require("crypto");
const fs = require("fs");
const http = require("http");
const path = require("path");

const os = require("os");

const APP_NAME = require("../package.json").productName;
const DATA_FOLDER = "Prevalens";                                  // fixed: see DATA_FOLDER in thesis_studio/config.py
// Electron names its own profile folder after productName, so that is fixed too.
if (!app.commandLine.hasSwitch("user-data-dir")) app.setPath("userData", path.join(app.getPath("appData"), DATA_FOLDER));

const STUDIO_DIR = path.resolve(__dirname, "..", "..");           // the app's folder (the repository)
const PYTHON = process.platform === "win32"
  ? path.join(STUDIO_DIR, ".venv", "Scripts", "python.exe")
  : path.join(STUDIO_DIR, ".venv", "bin", "python3");

// The same folder rules as thesis_studio/config.py: a fresh install keeps its data in the user-data
// folder; an older installation with data/thesis_studio.db inside the app folder keeps it there.
function userDataDir() {
  if (process.platform === "win32") return path.join(process.env.APPDATA || path.join(os.homedir(), "AppData", "Roaming"), DATA_FOLDER);
  if (process.platform === "darwin") return path.join(os.homedir(), "Library", "Application Support", DATA_FOLDER);
  return path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), ".local", "share"), DATA_FOLDER);
}
const LEGACY_INSTALL = !process.env.THESIS_STUDIO_DATA && fs.existsSync(path.join(STUDIO_DIR, "data", "thesis_studio.db"));
// Where the first project and the list of projects are kept; every later project has its own folder in projects/.
const ROOT_DIR = process.env.THESIS_STUDIO_DATA || (LEGACY_INSTALL ? path.join(STUDIO_DIR, "data") : userDataDir());
// The project that is open: the same rule as _open_project in thesis_studio/config.py.
function openProject() {
  if (process.env.THESIS_STUDIO_DB) return "";
  try {
    const data = JSON.parse(fs.readFileSync(path.join(ROOT_DIR, "projects.json"), "utf8"));
    const id = data.open || "";
    return /^[a-z0-9-]{1,40}$/.test(id) && data.projects.some((p) => p.id === id) ? id : "";
  } catch { return ""; }
}
const PROJECT = openProject();
const LEGACY = LEGACY_INSTALL && !PROJECT;
const DATA_DIR = PROJECT ? path.join(ROOT_DIR, "projects", PROJECT) : ROOT_DIR;
const LOG_DIR = path.join(DATA_DIR, "logs");
// Attached PDFs: stored relative to LIBRARY_DIR, copied into PAPERS_DIR.
const LIBRARY_DIR = LEGACY ? path.resolve(STUDIO_DIR, "..") : DATA_DIR;
const PAPERS_DIR = process.env.THESIS_STUDIO_PAPERS || (LEGACY ? path.join(LIBRARY_DIR, "03 Papers") : path.join(DATA_DIR, "papers"));
// Folders the window may open: the legacy installation's own rule, or the app's data folders.
const ALLOWED_ROOTS = LEGACY ? [path.resolve(STUDIO_DIR, "..", "..")]
  : [DATA_DIR, PAPERS_DIR, process.env.THESIS_STUDIO_BACKUPS, process.env.THESIS_STUDIO_EXPORTS].filter(Boolean);
const ICON = path.join(__dirname, "..", "build", "icon.ico");
const DEV_URL = process.env.THESIS_STUDIO_DEV_URL;                 // e.g. http://localhost:5173

let backend = null;
let win = null;
let splash = null;
let port = null;
let token = process.env.THESIS_STUDIO_DEV_TOKEN || "dev";
let quitting = false;

function log(line) {
  try {
    fs.mkdirSync(LOG_DIR, { recursive: true });
    fs.appendFileSync(path.join(LOG_DIR, "electron.log"), `${new Date().toISOString()} ${line}\n`);
  } catch { /* logging must never crash the app */ }
}

function isInside(root, target) {
  const rel = path.relative(root, path.resolve(target));
  return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel));
}

function startBackend() {
  token = crypto.randomBytes(24).toString("base64url");
  return new Promise((resolve, reject) => {
    if (!fs.existsSync(PYTHON)) {
      reject(new Error(`Python environment not found at ${PYTHON}`));
      return;
    }
    backend = spawn(PYTHON, ["-m", "thesis_studio.server", "--watch-stdin"], {
      cwd: STUDIO_DIR,
      env: { ...process.env, THESIS_STUDIO_TOKEN: token, PYTHONIOENCODING: "utf-8", PYTHONUNBUFFERED: "1" },
      windowsHide: true,
      stdio: ["pipe", "pipe", "pipe"],
    });
    // Loading the Python libraries can take over 40 s just after the laptop starts or wakes up.
    const timer = setTimeout(() => reject(new Error("The backend did not start within 3 minutes.")), 180000);
    let buffer = "";
    backend.stdout.on("data", (chunk) => {
      buffer += chunk.toString("utf8");
      let i;
      while ((i = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, i).trim();
        buffer = buffer.slice(i + 1);
        log(`backend: ${line}`);
        const ready = /^THESIS_STUDIO_READY (\d+)/.exec(line);
        const failed = /^THESIS_STUDIO_ERROR (.*)/.exec(line);
        if (ready) { clearTimeout(timer); resolve(Number(ready[1])); }
        if (failed) { clearTimeout(timer); reject(new Error(failed[1])); }
      }
    });
    backend.stderr.on("data", (chunk) => log(`backend stderr: ${chunk.toString("utf8").trim()}`));
    backend.on("exit", (code) => {
      log(`backend exited with ${code}`);
      backend = null;
      clearTimeout(timer);
      reject(new Error(`The backend stopped while starting (code ${code}).`));   // no effect once it is ready
      if (!quitting && win) {
        dialog.showErrorBox(APP_NAME, `The data service stopped unexpectedly (code ${code}).\n` +
          `See ${path.join(LOG_DIR, "server.log")}. The window will close.`);
        app.quit();
      }
    });
    backend.on("error", (err) => { clearTimeout(timer); reject(err); });
  });
}

function stopBackend() {
  return new Promise((resolve) => {
    if (!backend) return resolve();
    const proc = backend;
    const done = () => resolve();
    proc.once("exit", done);
    // Ask nicely: the backend finishes its work (a legacy installation rewrites its Thesis Hub), then exits.
    const req = http.request({ host: "127.0.0.1", port, path: "/api/shutdown", method: "POST",
      headers: { "X-Studio-Token": token, "Content-Type": "application/json", "Content-Length": 2 } });
    req.on("error", () => {});
    req.end("{}");
    try { proc.stdin.end(); } catch { /* already closed */ }
    setTimeout(() => { if (backend) { try { proc.kill(); } catch { /* gone */ } } resolve(); }, 5000);
  });
}

function showSplash() {
  splash = new BrowserWindow({ width: 420, height: 160, title: APP_NAME, resizable: false, maximizable: false,
    icon: fs.existsSync(ICON) ? ICON : undefined, autoHideMenuBar: true, webPreferences: { sandbox: true } });
  splash.on("closed", () => { splash = null; });
  splash.loadURL("data:text/html;charset=utf-8," + encodeURIComponent(`<!doctype html><html lang="en"><title>${APP_NAME}</title>
    <style>:root{color-scheme:light dark}body{font:16px system-ui;display:grid;place-content:center;height:90vh;text-align:center}</style>
    <p role="status">Starting. This can take a minute or two<br>if the computer is busy or has just woken up.</p></html>`));
}

function createWindow(url) {
  win = new BrowserWindow({
    width: 1400, height: 900, minWidth: 1000, minHeight: 660,
    title: APP_NAME,
    icon: fs.existsSync(ICON) ? ICON : undefined,
    backgroundColor: nativeTheme.shouldUseDarkColors ? "#151514" : "#f5f2ea",
    show: false,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: true,
    },
  });
  const origin = new URL(url).origin;
  win.webContents.on("will-navigate", (event, target) => {
    if (new URL(target).origin !== origin) {
      event.preventDefault();
      if (/^https:\/\//.test(target)) shell.openExternal(target);
    }
  });
  win.webContents.setWindowOpenHandler(({ url: target }) => {
    if (/^https:\/\//.test(target)) shell.openExternal(target);
    return { action: "deny" };
  });
  win.once("ready-to-show", () => { win.show(); if (splash) splash.close(); });
  win.on("closed", () => { win = null; });
  win.loadURL(url);
}

ipcMain.on("studio:config", (event) => {
  event.returnValue = { token, isElectron: true, version: app.getVersion() };
});

ipcMain.handle("studio:open-path", async (_event, target) => {
  if (typeof target !== "string" || !ALLOWED_ROOTS.some((root) => isInside(root, target))) {
    return "Refused: only the app's own data folders can be opened.";
  }
  return shell.openPath(path.resolve(target));
});

// Another project was chosen: start again, so the backend and this window read the new project's folders.
ipcMain.handle("studio:restart", () => { app.relaunch(); app.quit(); });

ipcMain.handle("studio:open-external", async (_event, url) => {
  if (typeof url === "string" && /^https:\/\//.test(url)) await shell.openExternal(url);
});

// Pick a PDF for a paper. PDFs live in the papers folder: one picked from elsewhere is copied there
// (never moved), so the library only ever links to files inside its own folder.
ipcMain.handle("studio:pick-pdf", async (_event, suggestedName) => {
  const res = await dialog.showOpenDialog(win, {
    title: "Choose the paper's PDF", defaultPath: PAPERS_DIR, properties: ["openFile"],
    filters: [{ name: "PDF", extensions: ["pdf"] }],
  });
  if (res.canceled || !res.filePaths.length) return null;
  let file = path.resolve(res.filePaths[0]);
  let copied = false;
  if (!isInside(LIBRARY_DIR, file)) {
    fs.mkdirSync(PAPERS_DIR, { recursive: true });
    const base = (typeof suggestedName === "string" && suggestedName.trim()
      ? suggestedName.trim().replace(/[^\w.-]+/g, "_") : path.basename(file, ".pdf")).slice(0, 80);
    let target = path.join(PAPERS_DIR, `${base}.pdf`);
    for (let n = 2; fs.existsSync(target); n++) target = path.join(PAPERS_DIR, `${base}_${n}.pdf`);
    fs.copyFileSync(file, target, fs.constants.COPYFILE_EXCL);
    file = target;
    copied = true;
  }
  return { relative: path.relative(LIBRARY_DIR, file), copied };
});

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => {
    const w = win || splash;
    if (w) { if (w.isMinimized()) w.restore(); w.focus(); }
  });

  app.whenReady().then(async () => {
    app.setAppUserModelId("Thesis.Studio");
    Menu.setApplicationMenu(null);
    try {
      if (DEV_URL) {
        createWindow(DEV_URL);
      } else {
        showSplash();
        port = await startBackend();
        createWindow(`http://127.0.0.1:${port}/`);
      }
    } catch (err) {
      if (quitting) return;                                       // the student closed the starting window
      log(`startup failed: ${err && err.stack ? err.stack : err}`);
      dialog.showErrorBox(`${APP_NAME} could not start`,
        `${err.message}\n\nDetails are in ${path.join(LOG_DIR, "server.log")} and electron.log.`);
      await stopBackend();
      app.exit(1);
    }
  });

  app.on("before-quit", (event) => {
    if (quitting || !backend) return;
    event.preventDefault();
    quitting = true;
    stopBackend().then(() => app.quit());
  });

  app.on("window-all-closed", () => app.quit());
}
