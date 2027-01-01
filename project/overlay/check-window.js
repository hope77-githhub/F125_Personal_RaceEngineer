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
const calls = { moveTop: 0, onTop: [], showInactive: 0, hide: 0, bounds: [] };
const screenEvents = {};
let primary = { id: 1, scaleFactor: 1, bounds: { x: 0, y: 0, width: 1920, height: 1080 } };
let minimized = false, visible = false;
let ui = { edit: false, autofit: 0, onScreen: false };   // what the overlay server answers on /api/ui
let state = {};                                          // ... and on /state
const posts = [];                                        // what the window sends to the server: [path, body]
let serverSaves = true, captures = 0, clock = Date.now();
let fitResult = { ok: true, layout: { x: 50, y: 60, scale: 0.9 } };   // what the halo search finds on the captured screen
let quiet = false;                                       // the window's own log lines are left out of the halo part
class Window {
  constructor() { this.webContents = { on() {} }; }
  setAlwaysOnTop(flag, level) { calls.onTop.push([flag, level]); }
  setBounds(bounds) { calls.bounds.push(bounds); }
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
const thumbnail = { isEmpty: () => false, getSize: () => ({ width: 16, height: 9 }), toBitmap: () => Buffer.alloc(16 * 9 * 4) };
const electron = {
  app: { whenReady: () => ({ then: callback => callback() }), on() {} },
  BrowserWindow: Window,
  screen: { getPrimaryDisplay: () => primary, on: (event, callback) => { screenEvents[event] = callback; } },
  globalShortcut: { register: key => { shortcuts.push(key); return true; }, unregisterAll() {} },
  desktopCapturer: { getSources: async () => { captures++; return [{ display_id: String(primary.id), thumbnail }]; } },
};
// a saved halo profile reaches /state the way server.js keeps it (the team of the car in view)
const http = { request: (url) => ({ on() {}, end(body) {
  const action = JSON.parse(body);
  posts.push([url.pathname, action]);
  if (url.pathname === '/api/halo-layout' && serverSaves) {
    const { x, y, scale, view } = action;
    state.haloLayouts[String(state.cars[state.viewCar].team)] = { x, y, scale, view };
  }
} }), get: (url, callback) => {
  const on = {};
  callback({ on: (event, fn) => { on[event] = fn; } });
  on.data(JSON.stringify(url.pathname === '/state' ? state : ui)); on.end();
  return { on() {} };
} };
const haloFit = { ...require('./halo-fit'), fitHalo: () => fitResult };   // the search itself: check-halo-fit.js
const source = fs.readFileSync(path.join(__dirname, 'janela', 'main.js'), 'utf8');
// timers: the 250 ms wait before a screen capture passes at once, the 2.5 s hotkey notice never comes
vm.runInNewContext(source, { require: name => name === 'electron' ? electron : name === 'http' ? http : /halo-fit\.js$/.test(name) ? haloFit : require(name),
  process, Buffer, console: { ...console, log: (...text) => { if (!quiet) console.log(...text); } }, URL, Date: class extends Date { static now() { return clock; } }, __dirname: path.join(__dirname, 'janela'),
  setTimeout: (fn, ms) => { if (ms <= 250) fn(); return 0; }, setInterval: (fn, ms) => { intervals.push([fn, ms]); return 0; } });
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

// the resolution or the display scaling changes while the overlay runs: the window covers the new screen
assert(typeof screenEvents['display-metrics-changed'] === 'function', 'display changes are not followed');
primary = { id: 1, scaleFactor: 1.5, bounds: { x: 0, y: 0, width: 3440, height: 1440 } };
screenEvents['display-metrics-changed']();
assert.deepStrictEqual(calls.bounds[calls.bounds.length - 1], primary.bounds, 'the window kept its old size');
assert(typeof screenEvents['display-added'] === 'function' && typeof screenEvents['display-removed'] === 'function');
console.log('Window follows the primary display when its resolution or scaling changes.');

// ---- halo profiles and the screen they were made on (the timer that fits the halo by itself while you drive)
(async () => {
  const autoFit = intervals.find(([, ms]) => ms === 1500)[0];
  quiet = true;
  const layouts = () => posts.filter(([p]) => p === '/api/halo-layout').map(([, action]) => action);
  const screenIs = (width, height) => { primary = { id: 1, scaleFactor: 1, bounds: { x: 0, y: 0, width, height } }; };
  screenIs(1920, 1080);
  state = { connected: true, paused: false, player: 0, viewCar: 0, ui: { all: true, halo: true, edit: false }, car: { speed: 210 },
    hudScales: { halo: 1 }, cars: [{ team: 220 }],
    haloLayouts: { 220: { x: 57.46, y: 55.23, scale: 0.76 }, default: { x: 58, y: 58, scale: 1 } } };

  // a profile from before profiles said which screen they were made on: taken to be made on this one, once
  serverSaves = false;   // even when that save does not arrive
  await autoFit(); await autoFit(); await autoFit();
  assert.deepStrictEqual(layouts(), [{ team: 'current', x: 57.46, y: 55.23, scale: 0.76, view: [1920, 1080] }],
    'a profile without a screen is not given this screen exactly once');
  assert.strictEqual(captures, 0, 'a profile without a screen was fitted again on the screen it was made on');
  serverSaves = true; state.haloLayouts[220].view = [1920, 1080];
  await autoFit(); await autoFit();
  assert.strictEqual(layouts().length, 1);
  assert.strictEqual(captures, 0, 'a profile was fitted again on its own screen');
  console.log('Halo profile without a screen: marked once as made on this screen, not fitted again on it.');

  // a screen of another shape: fitted again - every time, not only the first three (dock, undock, dock ...)
  const shapes = [[3440, 1440], [1920, 1080], [3440, 1440], [1920, 1200], [5120, 1440]];
  for (const [i, [width, height]] of shapes.entries()) {
    screenIs(width, height); clock += 21000;
    await autoFit();
    assert.strictEqual(captures, i + 1, `screen change ${i + 1} (${width}x${height}): the halo was not fitted again`);
    assert.deepStrictEqual(state.haloLayouts[220], { x: 50, y: 60, scale: 0.9, view: [width, height] });
    clock += 21000; await autoFit();
    assert.strictEqual(captures, i + 1, 'fitted twice on the same screen');
  }
  // the same shape at another resolution is the same profile
  screenIs(2560, 720); clock += 21000; await autoFit();
  assert.strictEqual(captures, shapes.length, 'fitted again on a screen of the same shape');
  console.log('Halo profile: fitted again on every screen of another shape (' + shapes.length + ' changes in one run).');

  // a team without a profile whose halo is not found: 3 tries, 20 s apart, then it is left alone
  state.cars[0].team = 3; fitResult = { ok: false, reason: 'halo not found' };
  const before = captures;
  await autoFit();
  for (let i = 0; i < 6; i++) { clock += 21000; await autoFit(); }
  assert.strictEqual(captures, before + 3, 'a halo that is not found is searched for without end');
  assert.strictEqual(layouts().length, 1 + shapes.length);
  console.log('Halo auto-fit: a halo that is not found is tried 3 times.');
})().catch((error) => { console.error(error); process.exit(1); });
