// Checks main.js start-up without opening a window on screen.
'use strict';
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const shortcuts = [];
const intervals = [];
const events = {};
let loadedUrl = '';
const calls = { moveTop: 0, onTop: [], showInactive: 0, hide: 0 };
let minimized = false, visible = false;
let ui = { edit: false, autofit: 0, onScreen: false };   // what the overlay server answers on /api/ui
class Window {
  constructor() { this.webContents = { on() {} }; }
  setAlwaysOnTop(flag, level) { calls.onTop.push([flag, level]); }
  setIgnoreMouseEvents() {}
  setFocusable() {}
  focus() {}
  blur() {}
  loadURL(url) { loadedUrl = url; }
  once(event, callback) { callback(); }
  on(event, callback) { events[event] = callback; }
  showInactive() { calls.showInactive++; minimized = false; visible = true; }
  hide() { calls.hide++; visible = false; }
  moveTop() { calls.moveTop++; }
  isDestroyed() { return false; }
  isMinimized() { return minimized; }
  isVisible() { return visible && !minimized; }
  getOpacity() { return 1; }
  setOpacity() {}
}
const electron = {
  app: { whenReady: () => ({ then: callback => callback() }), on() {} },
  BrowserWindow: Window,
  screen: { getPrimaryDisplay: () => ({ bounds: { x: 0, y: 0, width: 1920, height: 1080 } }) },
  globalShortcut: { register: key => { shortcuts.push(key); return true; }, unregisterAll() {} },
  desktopCapturer: { getSources: async () => [] },
};
const http = { request: () => ({ on() {}, end() {} }), get: (url, callback) => {
  const on = {};
  callback({ on: (event, fn) => { on[event] = fn; } });
  on.data(JSON.stringify(ui)); on.end();
  return { on() {} };
} };
const source = fs.readFileSync(path.join(__dirname, 'janela', 'main.js'), 'utf8');
vm.runInNewContext(source, { require: name => name === 'electron' ? electron : name === 'http' ? http : require(name),
  process, Buffer, console, URL, __dirname: path.join(__dirname, 'janela'), setTimeout: () => 0, setInterval: (fn, ms) => { intervals.push([fn, ms]); return 0; } });
assert.strictEqual(loadedUrl, 'http://127.0.0.1:8080/');
assert(shortcuts.length >= 9 && shortcuts.includes('Control+Alt+H') && shortcuts.includes('Control+Shift+H') && shortcuts.includes('Control+Alt+E'));
assert(shortcuts.includes('Control+Alt+A') && shortcuts.includes('Control+Alt+F9'), 'no halo auto-fit hotkey');
console.log('Window starts and registers the hotkeys (whole HUD has 3 alternatives, halo auto-fit Ctrl+Alt+A).');

// stays above the game: a short repeating timer re-raises it, and a minimise brings it straight back
const raise = intervals.find(([, ms]) => ms <= 1000 && ms !== 400);
assert(raise, 'no keep-on-top timer');
const poll = intervals.find(([, ms]) => ms === 400)[0];

// nothing to draw (no game, menus, garage, race over): no window over the game or the desktop, and none is raised
raise[0](); events.blur(); poll(); raise[0]();
assert.strictEqual(visible, false, 'a window is on the screen with nothing to draw');
assert.strictEqual(calls.moveTop, 0, 'a window with nothing to draw was raised above the game');
ui.onScreen = true; poll();
assert.strictEqual(visible, true, 'the window did not come back with the HUD');
ui.onScreen = false; poll();
assert.strictEqual(visible, true, 'the window left before the HUD had faded out');
poll(); poll(); poll(); raise[0]();
assert.strictEqual(visible, false, 'the window stayed on the screen with nothing to draw');
assert.strictEqual(calls.hide, 1);
ui.onScreen = true; poll(); raise[0]();
assert.strictEqual(visible, true);
console.log('Window leaves the screen while there is nothing to draw and comes back with the HUD.');

const before = calls.moveTop;
raise[0](); raise[0]();
assert.strictEqual(calls.moveTop, before + 2);
assert.deepStrictEqual(calls.onTop[calls.onTop.length - 1], [true, 'screen-saver']);
minimized = true; events.minimize();
assert.strictEqual(minimized, false, 'minimised window not restored');
assert(typeof events.blur === 'function');
console.log('Window re-raises itself above the game every ' + raise[1] + ' ms and after a minimise or blur.');
