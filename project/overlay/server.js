// F1 25 TV Overlay - telemetry server (no dependencies, Node 18+ only)
//
// Flow: F1 25 --UDP--> this server --SSE (HTTP)--> overlay.html
//
// Usage:
//   node server.js            listens to the game's telemetry (UDP 20777)
//   node server.js --demo     simulated data, to check the look without the game
//                              (--demo --quali: qualifying, --demo --practice: FP1; a race otherwise)
//   node server.js --debug    prints the size of every received packet
//
// 2026 layout checked against real dumps; 2025 keeps the previous layout.

'use strict';

const dgram = require('dgram');
const http = require('http');
const fs = require('fs');
const path = require('path');
const { createTurnTracker } = require('./curvas');
const turns = createTurnTracker(path.join(__dirname, 'curvas'));

const UDP_PORT = Number(process.env.UDP_PORT || 20777);
const HTTP_PORT = Number(process.env.HTTP_PORT || 8080);
const DEMO = process.argv.includes('--demo');
const PRACTICE = process.argv.includes('--practice');   // only with --demo: simulates a practice session (FP1)
const QUALI = process.argv.includes('--quali') || PRACTICE;   // only with --demo: a timed session (qualifying)
const DEBUG = process.argv.includes('--debug');
const NO_OPEN = process.argv.includes('--no-open') || process.env.NO_OPEN === '1';
const DUMP = process.argv.includes('--dump');     // saves 1 packet of each type to ./dump
const RECORD = process.argv.includes('--record'); // samples the player's data to ./dump

const MAX_CARS = 24;
const HEADER = 29;
const MAX_BODY = 8192;   // a radio line in Korean is JSON-escaped at 6 bytes a letter: 2048 cut the request off
const UI_KEYS = ['all', 'tower', 'lap', 'onboard', 'halo', 'cards', 'flags', 'fastest', 'edit', 'boxHide', 'radio', 'gapCycle',
  'car', 'compact', 'pauseHide'];
const OFFSET_HUDS = ['tower', 'onboard', 'lap', 'cards', 'flags', 'fastest', 'radio', 'car'];   // HUDs moved by --dx / --dy
// F1 AI Race Engineer: the driving preferences are remembered between runs (the HUD on/off switches start
// from their defaults each time, as before)
const PREF_KEYS = ['car', 'compact', 'pauseHide'];
const PREF_FILE = path.join(__dirname, 'hud-prefs.json');
const HALO_FILE = path.join(__dirname, 'halo-layouts.json');
const HUD_SCALE_FILE = path.join(__dirname, 'hud-scales.json');
const HUD_OFFSET_FILE = path.join(__dirname, 'hud-offsets.json');
const hudOffsets = {};   // offset of each HUD in % of the screen: { tower: { dx, dy } }
try {
  const saved = JSON.parse(fs.readFileSync(HUD_OFFSET_FILE, 'utf8'));
  for (const key of OFFSET_HUDS) {
    const o = saved[key];
    if (o && Number.isFinite(o.dx) && Number.isFinite(o.dy)) hudOffsets[key] = { dx: o.dx, dy: o.dy };
  }
} catch (_) { /* first run */ }
let haloLayouts = { default: { x: 58, y: 58, scale: 1 } };
try {
  const saved = JSON.parse(fs.readFileSync(HALO_FILE, 'utf8'));
  if (saved && typeof saved === 'object' && saved.default) haloLayouts = saved;
} catch (_) { /* first run */ }
const hudScales = { tower: 1, onboard: 1, halo: 1, lap: 1, cards: 1, flags: 1, fastest: 1, radio: 1, car: 1 };
try {
  const saved = JSON.parse(fs.readFileSync(HUD_SCALE_FILE, 'utf8'));
  for (const key of Object.keys(hudScales)) {
    if (Number.isFinite(saved[key]) && saved[key] >= 0.3 && saved[key] <= 3) hudScales[key] = saved[key];
  }
} catch (_) { /* first run */ }

// ----------------------------------------------------------------- state ---

const blankCar = (i) => ({
  idx: i, pos: 0, name: '', code: 'C' + String(i + 1).padStart(2, '0'),
  team: 255, color: '', num: 0, ai: 1,
  lastLap: 0, curLap: 0, bestLap: 0, bestFromHistory: false, lastSectors: [0, 0, 0], completedLapNum: 0,
  gapFront: 0, gapLeader: 0,
  totalDist: 0,   // F1 AI Race Engineer: metres driven in the session (lapped cars: "+1 LAP" in the tower)
  lap: 0, pit: 0, sector: 0, s1: 0, s2: 0, bs1: 0, bs2: 0, bs3: 0, bl1: 0, bl2: 0, bl3: 0,
  status: 0, result: 0, invalid: 0, penalties: 0,
  tyre: 0, tyreAge: 0,
});

const state = {
  connected: false,
  lastPacketAt: 0,
  format: 0,
  sessionUid: '',
  player: 0,
  viewCar: 0,
  spectating: false,
  sessionType: 0,
  isSprintRace: false,
  weekendSessions: [],
  totalLaps: 0,
  safetyCar: 0,     // 0 none, 1 safety car, 2 VSC, 3 formation lap
  safetyDelta: { seconds: null, available: false, updatedAt: 0, lastNonZeroAt: 0 },
  redFlag: false,
  fastestLap: null, // temporary FTLP announcement, separate from the record in state.best
  yellowZones: 0,   // how many marshal sectors show a yellow flag
  gamePaused: false,
  sessionTimeLeft: 0,
  numActive: 0,
  dbg: { counts: {}, sizes: {}, parsed: {} },   // diagnostics: how many packets of each id arrived
  ui: { all: true, tower: true, lap: true, onboard: false, halo: false, flags: true, fastest: true,
    mode: 'auto', cards: true, edit: false, toast: '', toastUntil: 0, autofit: 0,
    boxHide: true,   // F1 AI Race Engineer: hide the overlay while the player is in the box (see playerInBox)
    radio: true,     // F1 AI Race Engineer: team radio card while the engineer talks (see updateRadio)
    gapCycle: true,   // F1 AI Race Engineer: race tower gap alternates interval / leader every 5 s
    car: true,        // F1 AI Race Engineer: car status card (tyre wear, fuel, damage) in practice and the race
    compact: false,   // F1 AI Race Engineer: short tower, only the leader and the cars around the player
    pauseHide: true },   // F1 AI Race Engineer: hide the overlay while the game is paused (menus stay clear)
  turn: turns.state,
  haloLayouts,
  hudScales,
  hudOffsets,
  visible: false,   // game data has arrived (the HUD stays on screen even while the game is paused)
  playerInBox: false,   // F1 AI Race Engineer: the player's car is in the garage or the pit lane (lap data)
  playerDone: false,    // F1 AI Race Engineer: the player's own race is over: finished, retired, disqualified (lap data)
  sessionOver: false,   // F1 AI Race Engineer: the game has ended the session (SEND event, final classification)
  hide: 'no data',      // F1 AI Race Engineer: why the overlay is off the screen, '' while it is on (hideReason)
  radio: null,      // F1 AI Race Engineer: team radio card { id, text (engineer), driver, speakFrom, speakUntil, hideAt }
  // F1 AI Race Engineer: the viewed car's condition for the car status card. wear: tyre wear in % (null until
  // the car damage packet arrives); fuelLaps: laps of fuel in hand (+) or short (-); damage in %
  health: { wear: null, fuelLaps: null, damage: { wing: 0, rearWing: 0, floor: 0, diffuser: 0, sidepod: 0, engine: 0, gearbox: 0 } },
  paused: false,    // no packets for more than 3 s: data frozen
  best: { lap: 0, s1: 0, s2: 0, s3: 0 },
  car: { speed: 0, gear: 0, rpm: 0, maxRpm: 13000, throttle: 0, brake: 0, drs: 0,
    aeroMode: null, aeroAvailable: null, aeroActivationDistance: 0,
    overtakeAvailable: null, overtakeActive: null, overtakeActivationDistance: 0,
    regulations2026: null },
  ers: { store: 0, mode: 0 },
  cars: Array.from({ length: MAX_CARS }, (_, i) => blankCar(i)),
};

// -------------------------------------------------------------- parsers ---

// Accepts only the documented combinations; a size that merely divides evenly does not validate a layout.
function layoutOf(len, trailing, known) {
  for (const [count, stride] of known) {
    if (HEADER + trailing + count * stride === len) return { count, stride };
  }
  return null;
}

const seenPackets = new Set();
function note(id, len, layout) {
  state.dbg.parsed[id] = layout !== null;
  if (!DEBUG || seenPackets.has(id) || layout === 0) return;
  seenPackets.add(id);
  console.log(`[debug] id=${id} size=${len} layout=${layout ? `${layout.count} cars x ${layout.stride}` : 'NO MATCH'}`);
}

function msPlusMin(buf, off) {
  return buf.readUInt16LE(off) + buf.readUInt8(off + 2) * 60000;
}

function recomputeBest() {
  for (const [field, key] of [['bestLap', 'lap'], ['bs1', 's1'], ['bs2', 's2'], ['bs3', 's3']]) {
    const vals = state.cars.map(c => c[field]).filter(v => v > 0 && v < 600000);
    state.best[key] = vals.length ? Math.min(...vals) : 0;
  }
}

function parseLapData(buf) { // id 2
  const layout = layoutOf(buf.length, 2, [[24, 57], [22, 57]]);
  note(2, buf.length, layout);
  if (!layout) return;
  for (let i = 0; i < layout.count; i++) {
    const o = HEADER + i * layout.stride;
    const c = state.cars[i];
    const lastLap = buf.readUInt32LE(o);
    const lapNum = buf.readUInt8(o + 33);
    if (lapNum > c.lap && c.lap > 0 && c.s1 > 0 && c.s2 > 0 && lastLap > 0) {
      const s3 = lastLap - c.s1 - c.s2;
      if (s3 > 0 && s3 < 600000) {
        c.lastSectors = [c.s1, c.s2, s3];
        c.completedLapNum = c.lap;
      }
    } else if (lapNum < c.lap) {
      c.lastSectors = [0, 0, 0];
      c.completedLapNum = 0;
    }
    c.lastLap = lastLap;
    if (!c.bestFromHistory && c.lastLap > 0 && c.lastLap < 600000) {
      c.bestLap = c.bestLap ? Math.min(c.bestLap, c.lastLap) : c.lastLap;
    }
    c.curLap = buf.readUInt32LE(o + 4);
    c.s1 = msPlusMin(buf, o + 8);
    c.s2 = msPlusMin(buf, o + 11);
    c.gapFront = msPlusMin(buf, o + 14);
    c.gapLeader = msPlusMin(buf, o + 17);
    c.totalDist = buf.readFloatLE(o + 24);
    c.pos = buf.readUInt8(o + 32);
    c.lap = lapNum;
    c.pit = buf.readUInt8(o + 34);
    c.sector = buf.readUInt8(o + 36);
    c.invalid = buf.readUInt8(o + 37);
    c.penalties = buf.readUInt8(o + 38);
    c.status = buf.readUInt8(o + 44);
    c.result = buf.readUInt8(o + 45);
    // F1 AI Race Engineer: driver status 0 = in the garage (practice / qualifying menus), pit status 1 = pit lane,
    // 2 = in the pit box. The game sends 0 / 1 for the whole time the car sits in the garage.
    if (i === state.player) {
      state.playerInBox = c.status === 0 || c.pit > 0;
      // Result status 2 = active, 3 and up = finished, did not finish, disqualified, not classified, retired. It is
      // read again with every packet, so a flashback to before the crash puts the overlay back. Someone who only
      // watches a race has no race of their own to finish.
      if (c.result === 2 && !state.spectating && seenInSession.has(1)) playerDrove = true;
      state.playerDone = c.result >= 3 && (playerDrove || !state.spectating);
    }
    if (i === state.viewCar) {
      state.car.lapDistance = buf.readFloatLE(o + 20);
      state.car.lapNum = c.lap;
      state.car.inPit = c.pit;
      // F1 AI Race Engineer: with a known turn map, follow the lap distance on every lap-data packet
      // (telemetry packets alone can be sparse, e.g. in recordings)
      if (turns.state.status === 'ready') turns.sample(c.lap, state.car.lapDistance, state.car.steer || 0, c.pit || 0);
      // The game gives the delta in seconds, but no "delta active" bit.
      // Zero during an SC can mean the delta is no longer required.
      const delta = buf.readFloatLE(o + 28);
      if ((state.safetyCar === 1 || state.safetyCar === 2) && Number.isFinite(delta) && Math.abs(delta) < 300) {
        state.safetyDelta.seconds = delta;
        state.safetyDelta.updatedAt = Date.now();
        if (Math.abs(delta) >= 0.005) state.safetyDelta.lastNonZeroAt = Date.now();
      }
    }
  }
  recomputeBest();
}

// The 3 letters of the tower, from a surname in any script: accents go (Perez with an acute e -> PER), and the letters are counted
// whole - Hangul stays in syllables (NFD alone leaves its parts), an emoji is not cut in half.
function towerCode(base) {
  const plain = base.normalize('NFD').replace(/[\u0300-\u036f]/g, '').normalize('NFC');
  return [...plain].slice(0, 3).join('').toUpperCase();
}

function parseParticipants(buf) { // id 4
  const layout = layoutOf(buf.length, 1, [[24, 60], [22, 57]]);
  note(4, buf.length, layout);
  if (!layout) return;
  state.numActive = Math.min(layout.count, buf.readUInt8(HEADER));
  for (let i = 0; i < layout.count; i++) {
    const o = HEADER + 1 + i * layout.stride;
    const c = state.cars[i];
    const newer = layout.stride === 60;
    c.ai = buf.readUInt8(o);
    c.team = buf.readUInt8(o + (newer ? 5 : 3));
    c.num = buf.readUInt8(o + (newer ? 8 : 5));
    const nameStart = o + (newer ? 10 : 7);
    let raw = buf.toString('utf8', nameStart, nameStart + 32);
    const z = raw.indexOf('\0');
    if (z >= 0) raw = raw.slice(0, z);
    c.name = raw.replace(/\uFFFD+$/, '').trim();   // a name cut at 32 bytes in the middle of a letter ends in U+FFFD
    const parts = c.name.split(/\s+/).filter(Boolean);
    const base = parts.length ? parts[parts.length - 1] : '';
    c.code = base ? towerCode(base) : 'C' + String(i + 1).padStart(2, '0');
    const colorOffset = o + (newer ? 48 : 45);
    c.color = buf.readUInt8(o + (newer ? 47 : 44)) > 0
      ? '#' + buf.subarray(colorOffset, colorOffset + 3).toString('hex') : '';
  }
  for (let i = layout.count; i < MAX_CARS; i++) state.cars[i].pos = 0;
}

function parseCarTelemetry(buf, player) { // id 6
  const layout = layoutOf(buf.length, 3, [[24, 59], [22, 60]]);
  note(6, buf.length, layout);
  if (!layout || player >= layout.count) return;
  const o = HEADER + player * layout.stride;
  const car = state.car;
  car.speed = buf.readUInt16LE(o);
  car.throttle = buf.readFloatLE(o + 2);
  car.steer = buf.readFloatLE(o + 6);
  car.brake = buf.readFloatLE(o + 10);
  car.gear = buf.readInt8(o + 15);
  car.rpm = buf.readUInt16LE(o + 16);
  car.drs = state.format === 2026 ? 0 : buf.readUInt8(o + 18);
  turns.sample(car.lapNum, car.lapDistance, car.steer, car.inPit || 0);
}

function parseCarStatus(buf, player) { // id 7
  const layout = layoutOf(buf.length, 0, [[24, 59], [22, 55]]);
  note(7, buf.length, layout);
  if (!layout) return;
  for (let i = 0; i < layout.count; i++) {
    const o = HEADER + i * layout.stride;
    const c = state.cars[i];
    c.tyre = buf.readUInt8(o + 26);      // visual tyre compound
    c.tyreAge = buf.readUInt8(o + 27);
  }
  if (player < layout.count) {
    const o = HEADER + player * layout.stride;
    const m = buf.readUInt16LE(o + 17);
    if (m > 0) state.car.maxRpm = m;
    state.ers.store = buf.readFloatLE(o + 37);   // joules (experimental for 2026)
    state.ers.mode = buf.readUInt8(o + 41);
    state.car.fiaFlag = buf.readInt8(o + 28);   // flag shown to the player: 3 = yellow
    state.car.drsAllowed = state.format === 2026 ? 0 : buf.readUInt8(o + 22);
    const fuelLaps = buf.readFloatLE(o + 13);   // laps of fuel left over (+) or missing (-) at the flag
    state.health.fuelLaps = Number.isFinite(fuelLaps) && Math.abs(fuelLaps) < 100 ? Math.round(fuelLaps * 100) / 100 : null;
  }
}

// id 10: car damage. Tyre wear comes as 4 floats in the order RL, RR, FL, FR.
function parseCarDamage(buf, player) {
  const layout = layoutOf(buf.length, 0, [[24, 46], [22, 46]]);
  note(10, buf.length, layout);
  if (!layout || player >= layout.count) return;
  const o = HEADER + player * layout.stride;
  const wear = [0, 4, 8, 12].map(k => buf.readFloatLE(o + k));
  if (wear.every(v => Number.isFinite(v) && v >= 0 && v <= 100)) {
    const r = (v) => Math.round(v * 10) / 10;
    state.health.wear = { fl: r(wear[2]), fr: r(wear[3]), rl: r(wear[0]), rr: r(wear[1]) };
  }
  const pct = (at) => Math.min(100, buf.readUInt8(o + at));
  state.health.damage = { wing: Math.max(pct(28), pct(29)), rearWing: pct(30), floor: pct(31), diffuser: pct(32),
    sidepod: pct(33), gearbox: pct(36), engine: pct(37) };
}

function parseCarTelemetry2(buf, player) { // id 16: 2026 active aero and overtake mode
  const layout = layoutOf(buf.length, 0, [[24, 10]]);
  note(16, buf.length, layout);
  if (!layout || player >= layout.count) return;
  const o = HEADER + player * layout.stride;
  const car = state.car;
  car.aeroMode = buf.readUInt8(o);
  car.aeroAvailable = buf.readUInt8(o + 1);
  car.aeroActivationDistance = buf.readUInt16LE(o + 2);
  car.overtakeAvailable = buf.readUInt8(o + 4);
  car.overtakeActive = buf.readUInt8(o + 5);
  car.overtakeActivationDistance = buf.readUInt16LE(o + 6);
  car.regulations2026 = buf.readUInt8(o + 8);
}

function parseSession(buf) { // id 1: session type (practice / quali / race...), laps, flags
  note(1, buf.length, buf.length >= 43 ? 0 : null);
  if (buf.length >= 43) {
    state.totalLaps = buf.readUInt8(32);
    state.sessionType = buf.readUInt8(35);
    state.trackLength = buf.readUInt16LE(33);
    state.trackId = buf.readInt8(36);
    turns.setTrack(state.trackId, state.trackLength);
    state.sessionTimeLeft = buf.readUInt16LE(38);
    state.spectating = buf.readUInt8(44) === 1;
    state.gamePaused = buf.readUInt8(43) === 1;
    if (buf.length >= 154) {
      const safetyCar = buf.readUInt8(153);
      if (safetyCar !== state.safetyCar) state.safetyDelta = { seconds: null, available: false, updatedAt: 0, lastNonZeroAt: 0 };
      state.safetyCar = safetyCar;
      const zones = Math.min(21, buf.readUInt8(47));
      let yellow = 0;
      for (let z = 0; z < zones; z++) if (buf.readInt8(52 + z * 5) === 3) yellow++;
      state.yellowZones = yellow;
    }
    const viewed = buf.readUInt8(45);
    state.viewCar = state.spectating && viewed < MAX_CARS ? viewed : state.player;
    // Type 15 is used for both a normal race and the Sprint. On a Sprint
    // weekend the weekend structure also contains race 16 (Race 2).
    if (buf.length >= 745) {
      const count = Math.min(12, buf.readUInt8(732));
      state.weekendSessions = [...buf.subarray(733, 733 + count)];
      state.isSprintRace = state.sessionType === 15 && state.weekendSessions.includes(16);
    } else {
      state.weekendSessions = [];
      state.isSprintRace = false;
    }
  }
}

// id 11: lap history of ONE car per packet (the game cycles through the cars).
// The best valid lap is given by "bestLapTimeLapNum" (1-based; 0 = no lap yet).
function parseSessionHistory(buf) {
  note(11, buf.length, buf.length >= 50 ? 0 : null);
  if (buf.length < 50) return;
  const idx = buf.readUInt8(HEADER);
  const bestNum = buf.readUInt8(HEADER + 3);
  if (idx >= MAX_CARS) return;
  const numLaps = buf.readUInt8(HEADER + 1);
  const c = state.cars[idx];
  const o = 36 + (bestNum - 1) * 14;
  if (bestNum > 0 && bestNum <= numLaps && o + 4 <= buf.length) {
    c.bestLap = buf.readUInt32LE(o);
    c.bestFromHistory = true;
  }
  if (bestNum > 0 && bestNum <= numLaps) {
    for (const [field, sectorOffset] of [['bl1', 4], ['bl2', 7], ['bl3', 10]]) {
      const at = 36 + (bestNum - 1) * 14 + sectorOffset;
      c[field] = at + 3 <= buf.length ? msPlusMin(buf, at) : 0;
    }
  }
  for (const [field, offset, sectorOffset] of [['bs1', 4, 4], ['bs2', 5, 7], ['bs3', 6, 10]]) {
    const lapNum = buf.readUInt8(HEADER + offset);
    const at = 36 + (lapNum - 1) * 14 + sectorOffset;
    c[field] = lapNum > 0 && lapNum <= numLaps && at + 3 <= buf.length ? msPlusMin(buf, at) : 0;
  }
  recomputeBest();
}

const seenIds = new Set();
const dumpedIds = new Set();
const lastRecorded = {};
let lastFastestKey = '';

function parseEvent(buf) { // id 3: one-off broadcast events
  note(3, buf.length, buf.length >= 33 ? 0 : null);
  if (buf.length < 33) return;
  const code = buf.toString('ascii', HEADER, HEADER + 4);
  if (code === 'FTLP' && buf.length >= 38) {
    const idx = buf.readUInt8(33), seconds = buf.readFloatLE(34);
    if (idx >= MAX_CARS || !Number.isFinite(seconds) || seconds <= 0 || seconds > 600) return;
    const lapMs = Math.round(seconds * 1000);
    const key = state.sessionUid + ':' + idx + ':' + lapMs;
    if (key !== lastFastestKey) {
      lastFastestKey = key;
      state.fastestLap = { idx, lapMs, expiresAt: Date.now() + 8000 };
    }
  } else if (code === 'RDFL') {
    state.redFlag = true;
    state.safetyDelta = { seconds: null, available: false, updatedAt: 0, lastNonZeroAt: 0 };
  } else if (code === 'SSTA' || code === 'LGOT' || code === 'SEND') {
    state.redFlag = false;
    if (code !== 'LGOT') setSessionOver(code === 'SEND');
  } else if (code === 'FLBK') {
    state.redFlag = false;
    state.fastestLap = null;
    lastFastestKey = '';
  } else if (code === 'SCAR' && buf.length >= 35) {
    const type = buf.readUInt8(33), eventType = buf.readUInt8(34);
    if (eventType === 0 && type <= 3) state.safetyCar = type;
    if (eventType === 2 || eventType === 3) {
      state.safetyCar = 0;
      state.safetyDelta = { seconds: null, available: false, updatedAt: 0, lastNonZeroAt: 0 };
      if (eventType === 3) state.redFlag = false;
    }
  }
}

// F1 AI Race Engineer: the HUD's fast numbers (speed, gear, RPM, pedals) come in the car telemetry packet. The
// moment one arrives the state goes out to the page (onCarData, set by the stream below) instead of waiting for
// the next tick of a timer, and the page is told how far apart these packets are (state.carGap, ms, smoothed):
// it draws that far in the past to interpolate between two of them - about 27 ms at the game's 60 Hz setting,
// 60 ms at 20 Hz - instead of a fixed 50 ms.
let onCarData = null;
let carDataAt = 0, carGapMs = 50;
function markCarData() {
  const now = Date.now();
  const gap = now - carDataAt;
  if (carDataAt && gap > 2 && gap < 500) carGapMs += (gap - carGapMs) * 0.1;
  carDataAt = now;
  state.carGap = Math.round(carGapMs);
  if (onCarData) onCarData();
}

// F1 AI Race Engineer: what has to be known of a session before the overlay draws it: the session (1), the cars (2)
// and who drives them (4). The game sends the names only every 5 s. When they do not come, it is drawn without.
const NEEDED = [1, 2, 4], NEEDED_WITHIN_MS = 6000;
const seenInSession = new Set();
let sessionSeenAt = 0, playerDrove = false, overAt = 0, sessionTime = 0;

function setSessionOver(over) {
  state.sessionOver = over;
  overAt = sessionTime;
}

// Another session: nothing of the last one may stay on screen, not its drivers, flags or damage either.
function startSession() {
  seenInSession.clear();
  sessionSeenAt = Date.now();
  playerDrove = false;
  setSessionOver(false);
  state.cars.forEach((c, i) => Object.assign(c, blankCar(i)));
  state.best = { lap: 0, s1: 0, s2: 0, s3: 0 };
  state.playerInBox = state.playerDone = state.spectating = state.gamePaused = state.redFlag = false;
  state.safetyCar = state.yellowZones = 0;
  state.fastestLap = null;
  state.safetyDelta = { seconds: null, available: false, updatedAt: 0, lastNonZeroAt: 0 };
  state.health = { wear: null, fuelLaps: null, damage: { wing: 0, rearWing: 0, floor: 0, diffuser: 0, sidepod: 0, engine: 0, gearbox: 0 } };
  lastFastestKey = '';
}

function handlePacket(buf) {
  if (buf.length < HEADER) return;
  const id = buf.readUInt8(6);
  const player = buf.readUInt8(27);
  const format = buf.readUInt16LE(0);
  if (format !== 2025 && format !== 2026) return;
  const uid = buf.subarray(7, 15).toString('hex');
  sessionTime = buf.readFloatLE(15);
  if (state.sessionUid !== uid) startSession();
  // the session clock runs on behind the results screen; when it goes back the session was started again
  else if (state.sessionOver && sessionTime < overAt - 1) setSessionOver(false);
  seenInSession.add(id);
  state.sessionUid = uid;
  state.connected = true;
  state.lastPacketAt = Date.now();
  state.format = format;
  state.player = player;
  if (!state.spectating) state.viewCar = player;
  state.dbg.counts[id] = (state.dbg.counts[id] || 0) + 1;
  state.dbg.sizes[id] = buf.length;
  if (DEBUG && !seenIds.has(id)) {
    seenIds.add(id);
    console.log(`[debug] packet id=${id} size=${buf.length} (format ${state.format}, player=${player})`);
  }
  if (DUMP && !dumpedIds.has(id)) {
    dumpedIds.add(id);
    const dir = path.join(__dirname, 'dump');
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, `id${id}-size${buf.length}.bin`), buf);
  }
  if (RECORD && [2, 6, 7].includes(id) && player < MAX_CARS && Date.now() - (lastRecorded[id] || 0) >= 500) {
    const layouts = { 2: layoutOf(buf.length, 2, [[24, 57], [22, 57]]),
      6: layoutOf(buf.length, 3, [[24, 59], [22, 60]]), 7: layoutOf(buf.length, 0, [[24, 59], [22, 55]]) };
    const layout = layouts[id];
    if (layout && player < layout.count) {
      lastRecorded[id] = Date.now();
      fs.mkdirSync(path.join(__dirname, 'dump'), { recursive: true });
      const entry = { at: new Date().toISOString(), format, id, player,
        bytes: buf.subarray(HEADER + player * layout.stride, HEADER + (player + 1) * layout.stride).toString('hex') };
      fs.appendFileSync(path.join(__dirname, 'dump', 'player-samples.jsonl'), JSON.stringify(entry) + '\n');
    }
  }
  try {
    if (id === 1) parseSession(buf);
    else if (id === 3) parseEvent(buf);
    else if (id === 11) parseSessionHistory(buf);
    else if (id === 2) parseLapData(buf);
    else if (id === 4) parseParticipants(buf);
    else if (id === 8) setSessionOver(true);   // final classification: the results screen
    else if (id === 6) parseCarTelemetry(buf, state.viewCar);
    else if (id === 7) parseCarStatus(buf, state.viewCar);
    else if (id === 10) parseCarDamage(buf, state.viewCar);
    else if (id === 16) parseCarTelemetry2(buf, state.viewCar);
  } catch (err) {
    if (DEBUG) console.log('[debug] could not read packet', id, err.message);
  }
  if (id === 6) markCarData();
}

// ----------------------------------------------------------------- demo ---

function startDemo() {
  const names = ['Alves', 'Brandt', 'Castro', 'Duarte', 'Eriksen', 'Ferrer', 'Giraud', 'Hoshino',
    'Ivanov', 'Jansen', 'Keller', 'Lopes', 'Marin', 'Novak', 'Okafor', 'Prado', 'Quinn',
    'Rossi', 'Sato', 'Tavares'];
  const base = names.map((_, i) => 80 + ((i * 7) % 11) * 0.6);
  const dist = names.map((_, i) => -i * 40);
  const LAP = 5200;
  names.forEach((n, i) => {
    const c = state.cars[i];
    c.name = n; c.code = n.slice(0, 3).toUpperCase(); c.team = Math.floor(i / 2) % 10;
    c.num = i + 1; c.ai = i === 0 ? 0 : 1; c.tyre = [16, 17, 18][i % 3]; c.tyreAge = 3 + (i % 5);
  });
  state.player = 0;
  state.connected = true;
  state.numActive = names.length;
  state.sessionType = PRACTICE ? 1 : QUALI ? 6 : 15;   // 1 = FP1, 6 = Q2, 15 = race
  state.weekendSessions = PRACTICE ? [1, 2, 3, 5, 6, 7, 15] : [5, 6, 7, 15];
  state.isSprintRace = false;
  state.totalLaps = 57;
  state.format = 2026;
  state.sessionTimeLeft = QUALI ? 720 : 0;
  if (QUALI) {
    // fake best laps; the last 3 cars have no time yet
    names.forEach((_, i) => {
      const c = state.cars[i];
      c.bestLap = i < names.length - 3 ? 88000 + ((i * 7) % 17) * 190 + 340 : 0;
      c.bl1 = c.bestLap ? Math.round(c.bestLap * 0.31) : 0; c.bl2 = c.bestLap ? Math.round(c.bestLap * 0.34) : 0;
      c.bl3 = c.bestLap ? c.bestLap - c.bl1 - c.bl2 : 0;
    });
  }
  let t = 0, fastestCycle = -1, demoLapped = false;
  // F1 AI Race Engineer: a team radio line every 20 s, as the web app sends them while it plays the engineer
  const DEMO_RADIO = [
    { text: 'That lap was zero point four seconds off your best. We lost the most time at turn seven on that lap. You were late on the brakes there.' },
    { driver: 'Can I catch the car ahead?', text: 'Gap to car ahead is 0.8 seconds, overtake mode available.' },
    { text: 'At this rate the tyres will not reach the pit window. Look after them now: smooth on the throttle and lift a little before the big stops.' },
    { driver: 'How are the tyres?', text: 'Tyre wear is ten percent on the worst tyre.' },
  ];
  const demoRadio = { next: 3, n: 0 };
  setInterval(() => {
    const dt = 0.05; t += dt;
    names.forEach((_, i) => { dist[i] += (base[i] + Math.sin(t / 3 + i) * 3) * dt; });
    // F1 AI Race Engineer: the last car of the race demo is a backmarker, the second last is about to be lapped
    if (!QUALI && !demoLapped) {
      demoLapped = true;
      state.trackLength = LAP;
      dist[names.length - 1] -= LAP * 1.2;
      dist[names.length - 2] -= LAP * 0.995;
    }
    if (QUALI) state.sessionTimeLeft = Math.max(0, 720 - Math.floor(t));
    const order = names.map((_, i) => i).sort((a, b) => dist[b] - dist[a]);
    order.forEach((idx, p) => {
      const c = state.cars[idx];
      c.pos = p + 1;
      const v = base[idx];
      c.gapFront = p === 0 ? 0 : Math.round(((dist[order[p - 1]] - dist[idx]) / v) * 1000);
      c.gapLeader = p === 0 ? 0 : Math.round(((dist[order[0]] - dist[idx]) / v) * 1000);
      c.totalDist = dist[idx];
      const demoLap = Math.max(1, Math.floor(dist[idx] / LAP) + 1);
      if ((!QUALI || PRACTICE) && demoLap > c.lap && c.lap > 0) {   // a closed lap (race and practice lap card)
        c.lastSectors = [c.s1, c.s2, 91234 + idx * 137 - c.s1 - c.s2];
        c.completedLapNum = c.lap;
      }
      c.lap = demoLap;
      c.curLap = Math.round(((dist[idx] % LAP + LAP) % LAP) / v * 1000);
      c.lastLap = 91234 + idx * 137;
      c.pit = idx === 7 && Math.floor(t / 6) % 4 === 3 ? 1 : 0;
      c.status = c.pit ? 0 : QUALI ? 1 : 4;
      c.result = 2;
      c.s1 = c.curLap > 28000 ? 28000 + idx * 19 : 0;
      c.s2 = c.curLap > 58000 ? 30000 + idx * 13 : 0;
      c.bs1 = 27500 + idx * 19; c.bs2 = 29500 + idx * 13; c.bs3 = 31000 + idx * 17;
      c.sector = c.curLap < 28000 ? 0 : c.curLap < 58000 ? 1 : 2;
      if (QUALI) { c.s1 = c.sector > 0 ? 27000 + ((idx * 37) % 1800) : 0; c.s2 = c.sector > 1 ? 29000 + ((idx * 53) % 1800) : 0; }
    });
    state.cars.slice(names.length).forEach((c) => { c.pos = 0; });
    if (QUALI) {
      // in quali the position comes from the best time; everyone "in the pits"
      const byBest = names.map((_, i) => i).sort((a, b) => (state.cars[a].bestLap || 1e9) - (state.cars[b].bestLap || 1e9));
      byBest.forEach((idx, p) => { state.cars[idx].pos = p + 1; state.cars[idx].pit = 0;
        state.cars[idx].status = idx !== state.player && Math.floor(t / 12 + idx / 3) % 3 === 0 ? 0 : 1; });   // the player stays out
    }
    const k = (Math.sin(t / 2.2) + 1) / 2;
    const car = state.car;
    car.speed = Math.round(70 + k * 250);
    car.gear = Math.max(1, Math.min(8, 1 + Math.floor(car.speed / 42)));
    car.maxRpm = 13000;
    car.rpm = Math.round(7500 + ((car.speed % 42) / 42) * 5200);
    car.throttle = Math.max(0, Math.cos(t / 2.2));
    car.brake = Math.max(0, -Math.cos(t / 2.2) * 0.9);
    car.drs = k > 0.85 ? 1 : 0;
    car.aeroMode = k > 0.6 ? 1 : 0;
    car.aeroAvailable = 1;
    car.aeroActivationDistance = car.aeroMode ? 0 : Math.round((0.6 - k) * 200);
    car.overtakeAvailable = k > 0.55 ? 1 : 0;
    car.overtakeActive = k > 0.85 ? 1 : 0;
    car.overtakeActivationDistance = car.overtakeAvailable ? 0 : Math.round((0.55 - k) * 220);
    car.regulations2026 = 1;
    state.ers.store = Math.round(2_000_000 + Math.sin(t / 5) * 1_800_000);
    state.ers.mode = k > 0.78 ? 3 : 1;
    // Demo of track situations: VSC, SC with delta, SC without delta and red flag.
    const phase = Math.floor(t / 8) % 6;
    state.safetyCar = phase === 2 ? 2 : phase === 3 || phase === 4 ? 1 : 0;
    state.yellowZones = phase === 1 ? 2 : 0;
    state.redFlag = phase === 5;
    const withDelta = phase === 2 || phase === 3;
    state.safetyDelta = withDelta ? { seconds: Math.sin(t * 0.8) * 1.8 + 0.35,
      available: true, updatedAt: Date.now(), lastNonZeroAt: Date.now() }
      : { seconds: null, available: false, updatedAt: 0, lastNonZeroAt: 0 };
    const cycle = Math.floor(t / 36);
    if (cycle !== fastestCycle) {
      fastestCycle = cycle;
      state.fastestLap = { idx: cycle % names.length, lapMs: 76213 + cycle * 77, expiresAt: Date.now() + 8000 };
    }
    car.steer = Math.sin(t / 1.3) * 0.5;
    state.turn.status = 'ready'; state.turn.total = 19; state.turn.n = 1 + Math.floor(((t / 6) % 1) * 19);
    state.turn.dir = [1, 2, 5, 8, 11, 14, 17].includes(state.turn.n) ? 'L' : 'R';   // demo: a mix of left and right
    const demoLaps = state.cars.slice(0, names.length).map(c => c.bestLap).filter(Boolean);
    state.best = { lap: demoLaps.length ? Math.min(...demoLaps) : 0,
      s1: 27500, s2: 29500, s3: 31000 };
    const stint = (t % 240) / 240;   // F1 AI Race Engineer: car status card: a 4-minute "stint"
    state.health = { wear: { fl: +(6 + stint * 52).toFixed(1), fr: +(5 + stint * 47).toFixed(1), rl: +(8 + stint * 60).toFixed(1), rr: +(7 + stint * 57).toFixed(1) },
      fuelLaps: +(1.2 - stint * 1.7).toFixed(2),
      damage: { wing: stint > 0.5 ? 14 : 0, rearWing: 0, floor: stint > 0.75 ? 6 : 0, diffuser: 0, sidepod: 0, engine: 0, gearbox: 0 } };
    if (t >= demoRadio.next) {
      demoRadio.n += 1;
      updateRadio({ action: 'start', id: 'demo' + demoRadio.n, ...DEMO_RADIO[(demoRadio.n - 1) % DEMO_RADIO.length], delayMs: 600 });
      demoRadio.next = t + 20;
    }
    state.lastPacketAt = Date.now();
    markCarData();
  }, 50);
}

// ----------------------------------------------------------------- http ---

try {
  const saved = JSON.parse(fs.readFileSync(PREF_FILE, 'utf8'));
  for (const key of PREF_KEYS) if (typeof saved[key] === 'boolean') state.ui[key] = saved[key];
} catch (_) { /* first run */ }

const clients = new Set();

function updateUi(action) {
  if (!action || typeof action !== 'object' || Array.isArray(action)) return false;
  const ui = state.ui;
  let label = '';
  if (UI_KEYS.includes(action.toggle)) {
    ui[action.toggle] = !ui[action.toggle];
    label = `${action.toggle.toUpperCase()}: ${ui[action.toggle] ? 'ON' : 'OFF'}`;
  } else if (UI_KEYS.includes(action.set) && typeof action.value === 'boolean') {   // F1 AI Race Engineer: set, not toggle
    ui[action.set] = action.value;
    label = `${action.set.toUpperCase()}: ${action.value ? 'ON' : 'OFF'}`;
  } else if (action.autofit === true) {   // halo auto-fit request: the overlay window (janela/main.js) runs it
    ui.autofit = (ui.autofit || 0) + 1;
    label = 'HALO AUTO-FIT...';
  } else if (typeof action.toast === 'string') {
    label = action.toast.slice(0, 90);
  } else if (action.cycleMode === true) {
    ui.mode = { auto: 'quali', quali: 'race', race: 'auto' }[ui.mode];
    label = `MODE: ${ui.mode.toUpperCase()}`;
  } else if (['auto', 'quali', 'race'].includes(action.mode)) {
    ui.mode = action.mode;
    label = `MODE: ${ui.mode.toUpperCase()}`;
  } else return false;
  const changed = action.toggle || action.set;
  if (PREF_KEYS.includes(changed)) {
    try { fs.writeFileSync(PREF_FILE, JSON.stringify(Object.fromEntries(PREF_KEYS.map(k => [k, !!ui[k]])), null, 2) + '\n'); } catch (_) {}
  }
  ui.toast = label;
  ui.toastUntil = Date.now() + (typeof action.toast === 'string' ? 6000 : 1800);
  if (require.main === module) console.log('[ui] ' + label);
  return true;
}

// F1 AI Race Engineer: team radio card. The web app plays the engineer's lines; it sends 'start' as a line
// begins (the radio chime plays first: delayMs until the voice, durationMs of the voice) and 'end' when it stops.
// The card shows the words as they are spoken and stays RADIO_LINGER_MS after the line; a line whose 'end'
// never comes (browser closed) clears itself.
const RADIO_LINGER_MS = 2500;
const RADIO_MS_PER_WORD = 380;   // when the length of the voice is not known
// A longer line is cut at a whole word. The card shows 18 lines of about 14 letters, so a line at the limit fits.
const RADIO_MAX_CHARS = 240;
function clipWords(text, max) {
  if (text.length <= max) return text;
  const head = text.slice(0, max + 1), at = head.lastIndexOf(' ');
  return (at > 0 ? head.slice(0, at) : text.slice(0, max)) + '\u2026';
}
function numberIn(v, lo, hi) {
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : 0;
}
function updateRadio(action) {
  if (!action || typeof action !== 'object') return false;
  const id = String(action.id || '').slice(0, 80);
  const now = Date.now();
  if (action.action === 'start') {
    const spoken = String(action.text || '').replace(/\s+/g, ' ').trim().slice(0, 400);
    if (!spoken) return false;
    const text = clipWords(spoken, RADIO_MAX_CHARS);
    const speakFrom = now + numberIn(action.delayMs, 0, 5000);
    const duration = numberIn(action.durationMs, 0, 30000) || spoken.split(' ').length * RADIO_MS_PER_WORD;
    const driver = String(action.driver || '').replace(/\s+/g, ' ').trim().slice(0, 160);   // the driver's words, if any
    state.radio = { id, text, driver, shownAt: now, speakFrom, speakUntil: speakFrom + duration,
      hideAt: speakFrom + duration + RADIO_LINGER_MS };
    return true;
  }
  if (action.action === 'end') {
    const r = state.radio;
    if (r && r.id === id) {   // an 'end' for an older line (replaced by a newer one) is ignored
      r.speakUntil = Math.min(r.speakUntil, now);
      r.hideAt = Math.min(r.hideAt, now + RADIO_LINGER_MS);
    }
    return true;
  }
  return false;
}

function updateHaloLayout(action) {
  if (!action || typeof action !== 'object') return false;
  const team = action.team === 'default' ? 'default'
    : action.team === 'current' ? String(state.cars[state.viewCar]?.team ?? 255) : '';
  const profile = team === '255' ? 'default' : team;
  if (!profile || !['x', 'y', 'scale'].some(k => action[k] !== undefined)) return false;
  const base = haloLayouts[profile] || haloLayouts.default;
  const next = { ...base };
  for (const [field, min, max] of [['x', 10, 90], ['y', 10, 85], ['scale', 0.5, 2]]) {
    if (action[field] === undefined) continue;
    const value = Number(action[field]);
    if (!Number.isFinite(value) || value < min || value > max) return false;
    next[field] = value;
  }
  // The screen (CSS px) the profile was made on: janela/main.js fits a team again on a screen of another shape.
  // A change that does not say which screen it was made on (the /control page, which may be open on a phone or
  // another monitor) leaves the profile without one. The overlay window then takes it to have been made on the
  // screen it covers and sends the same profile back with that view, once per team each time it runs
  // (janela/main.js); until then a profile without a view is never re-fitted automatically.
  const view = Array.isArray(action.view) && action.view.length === 2 ? action.view.map(Number) : null;
  if (view && view.every(v => Number.isFinite(v) && v > 0 && v < 100000)) next.view = view; else delete next.view;
  haloLayouts[profile] = next;
  // a file that cannot be written (read-only, locked) must not stop the overlay: the change holds until it closes
  try { fs.writeFileSync(HALO_FILE, JSON.stringify(haloLayouts, null, 2) + '\n'); } catch (_) {}
  return true;
}

function updateHudScale(action) {
  if (!action || !Object.hasOwn(hudScales, action.component)) return false;
  const value = Number(action.scale);
  if (!Number.isFinite(value) || value < 0.3 || value > 3) return false;
  hudScales[action.component] = value;
  try { fs.writeFileSync(HUD_SCALE_FILE, JSON.stringify(hudScales, null, 2) + '\n'); } catch (_) {}
  return true;
}

function updateHudOffset(action) {
  if (!action || !OFFSET_HUDS.includes(action.component)) return false;
  if (action.reset === true) delete hudOffsets[action.component];
  else {
    const dx = Number(action.dx), dy = Number(action.dy);
    if (!Number.isFinite(dx) || !Number.isFinite(dy) || Math.abs(dx) > 100 || Math.abs(dy) > 100) return false;
    hudOffsets[action.component] = { dx: Math.round(dx * 100) / 100, dy: Math.round(dy * 100) / 100 };
  }
  try { fs.writeFileSync(HUD_OFFSET_FILE, JSON.stringify(hudOffsets, null, 2) + '\n'); } catch (_) {}
  return true;
}

// F1 AI Race Engineer: the overlay is there for driving. This is the one place that decides it, for the page
// (overlay.html), the window (janela/main.js takes itself off the screen too) and the control panel. '' = on screen.
function hideReason() {
  const ui = state.ui;
  if (ui.edit) return '';                                    // the HUDs are being arranged
  if (!state.visible) return 'no data';
  if (!ui.all) return 'off';
  if (ui.pauseHide && state.gamePaused) return 'paused';     // the pause menu and its screens stay clear
  if (state.sessionOver || state.playerDone) return 'finished';
  if (ui.boxHide && state.playerInBox && !state.spectating) return 'box';   // garage, pit lane
  return '';
}

const HIDE_AFTER_MS = 3000;   // the game sends 60 packets a second while driving: 3 s of none means it stopped
function refreshLink() {
  const idle = Date.now() - state.lastPacketAt;
  state.connected = idle < 3000;
  state.paused = state.lastPacketAt > 0 && idle >= 3000;
  // F1 AI Race Engineer: the HUD shows only while the game sends data. After HIDE_AFTER_MS without a packet (game
  // closed, menus, a pause in which the game stops sending) it steps aside, and comes back with the next packet.
  const known = NEEDED.every(id => seenInSession.has(id)) || Date.now() - sessionSeenAt >= NEEDED_WITHIN_MS;
  state.visible = state.lastPacketAt > 0 && idle < HIDE_AFTER_MS && known;
  state.hide = hideReason();
  const delta = state.safetyDelta;
  delta.available = (state.safetyCar === 1 || state.safetyCar === 2)
    && Date.now() - delta.updatedAt < 1000 && Date.now() - delta.lastNonZeroAt < 1000;
}

// Opens the control panel in the default browser (a fixed local address only; failures are ignored).
function openControlPanel(url) {
  try {
    const { spawn } = require('child_process');
    const cmd = process.platform === 'win32' ? ['cmd', ['/c', 'start', '""', url]]
      : process.platform === 'darwin' ? ['open', [url]] : ['xdg-open', [url]];
    const child = spawn(cmd[0], cmd[1], { stdio: 'ignore', detached: true, windowsHide: true });
    child.on('error', () => {});
    child.unref();
  } catch (_) { /* no browser: open the address manually */ }
}

// Only this PC's own pages and programs may change anything. A web site open in the browser can send a POST here
// too: it could switch on edit mode (the window then takes the mouse from the game), hide HUDs or write the layout
// files. Such a request names its own site as Origin, and one that reaches this port under another name (DNS
// rebinding) carries that name as Host. The overlay's pages post from the address they were loaded from (Origin =
// http://Host); the web app's backend and the overlay window send no Origin at all.
function ownRequest(headers) {
  const host = String((headers && headers.host) || '').toLowerCase();
  if (!['127.0.0.1', 'localhost', '[::1]'].includes(host.replace(/:\d+$/, ''))) return false;
  const origin = headers.origin;
  return origin === undefined || String(origin).toLowerCase() === 'http://' + host;
}

function route(req, res) {
  const url = (req.url || '/').split('?')[0];
  if (req.method === 'POST' && !ownRequest(req.headers)) {
    res.writeHead(403, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
    res.end(JSON.stringify({ error: 'not allowed' }));
    return;
  }
  if (req.method === 'POST' && (url === '/api/ui' || url === '/api/halo-layout' || url === '/api/scale' || url === '/api/offset'
      || url === '/api/radio')) {
    let body = '';
    req.on('data', chunk => {
      body += chunk;
      if (body.length > MAX_BODY) req.destroy();
    });
    req.on('end', () => {
      let action;
      try { action = JSON.parse(body); } catch (_) {}
      let ok = false;
      try {
        ok = url === '/api/ui' ? updateUi(action)
          : url === '/api/radio' ? updateRadio(action)
          : url === '/api/halo-layout' ? updateHaloLayout(action)
          : url === '/api/offset' ? updateHudOffset(action) : updateHudScale(action);
      } catch (err) { requestFailed(res, err); return; }
      res.writeHead(ok ? 200 : 400, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
      res.end(JSON.stringify(ok ? (url === '/api/ui' ? state.ui : url === '/api/radio' ? { radio: state.radio }
        : url === '/api/halo-layout' ? state.haloLayouts
        : url === '/api/offset' ? state.hudOffsets : state.hudScales) : { error: 'invalid action' }));
    });
  } else if (req.method === 'POST' && url === '/api/error') {
    // F1 AI Race Engineer: an error in the page is printed here, so the app finds it for its bug log
    let body = '';
    req.on('data', chunk => { if (body.length < 4000) body += chunk; });
    req.on('end', () => { console.error('Page error: ' + body.slice(0, 4000)); res.writeHead(204); res.end(); });
  } else if (req.method === 'GET' && (url === '/theme-broadcast.css' || url === '/theme-broadcast.js')) {
    // F1 AI Race Engineer: broadcast theme (stylesheet + helper script)
    fs.readFile(path.join(__dirname, url.slice(1)), (err, data) => {
      if (err) { res.writeHead(404); res.end(''); return; }
      res.writeHead(200, { 'Content-Type': url.endsWith('.css') ? 'text/css; charset=utf-8' : 'text/javascript; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(data);
    });
  } else if (req.method === 'GET' && url.startsWith('/local-assets/')) {
    // F1 AI Race Engineer: user-supplied artwork (logo, fonts, team logos), git-ignored
    const base = path.join(__dirname, 'local-assets');
    if (url === '/local-assets/index.json') {
      const files = [];
      const walk = (dir, rel) => {
        let entries = [];
        try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch (_) { return; }
        for (const e of entries) {
          const r = rel ? rel + '/' + e.name : e.name;
          if (e.isDirectory()) walk(path.join(dir, e.name), r); else files.push(r);
        }
      };
      walk(base, '');
      res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
      res.end(JSON.stringify({ files }));
      return;
    }
    const file = path.normalize(path.join(base, decodeURIComponent(url.slice('/local-assets/'.length))));
    const types = { '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.jpg': 'image/jpeg',
      '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf' };
    const type = types[path.extname(file).toLowerCase()];
    if (!file.startsWith(base + path.sep) || !type) { res.writeHead(404); res.end(''); return; }
    fs.readFile(file, (err, data) => {
      if (err) { res.writeHead(404); res.end(''); return; }
      res.writeHead(200, { 'Content-Type': type, 'Cache-Control': 'no-store' });
      res.end(data);
    });
  } else if (req.method === 'GET' && (url === '/' || url === '/overlay.html' || url === '/control')) {
    fs.readFile(path.join(__dirname, url === '/control' ? 'control.html' : 'overlay.html'), (err, data) => {
      if (err) { res.writeHead(500); res.end('overlay.html not found'); return; }
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(data);
    });
  } else if (url === '/events') {
    res.writeHead(200, {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-store',
      Connection: 'keep-alive',
    });
    res.write('retry: 1000\n\n');
    clients.add(res);
    req.on('close', () => clients.delete(res));
  } else if (req.method === 'GET' && url === '/api/ui') {
    res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
    refreshLink();
    // onScreen: the window is needed, for the HUD or for a notice at the bottom (janela/main.js)
    res.end(JSON.stringify({ ...state.ui, onScreen: !state.hide || Date.now() < state.ui.toastUntil }));
  } else if (url === '/state') {
    refreshLink();
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(state));
  } else {
    res.writeHead(404); res.end('not found');
  }
}

// One bad request must not stop the overlay (the HUD would blink and its switches reset when the app starts it
// again): an address that cannot be decoded ("/local-assets/%") or names no possible file ("%00") is answered
// 400, anything else that goes wrong 500.
function requestFailed(res, err) {
  const badPath = err instanceof URIError || (err && err.code === 'ERR_INVALID_ARG_VALUE');
  if (!badPath) console.error('Request failed: ' + ((err && err.message) || err));
  try {
    if (!res.headersSent) res.writeHead(badPath ? 400 : 500);
    res.end('');
  } catch (_) { /* the connection is gone */ }
}
function handleRequest(req, res) {
  try { route(req, res); } catch (err) { requestFailed(res, err); }
}
const server = http.createServer(handleRequest);

if (require.main === module) {
  // F1 AI Race Engineer: push the state as fast as the game's 60 Hz data changes it (it used to go out every
  // 50 ms, which made the HUD step), and at least every 100 ms for UI changes and the idle / paused state. Each
  // frame carries sentAt (this PC's clock) so the page can place it on a timeline and interpolate between frames.
  // One frame per car telemetry packet, sent as soon as the packets that arrived with it are read (setImmediate
  // runs right after this batch of datagrams): the page gets the car's numbers about 1 ms after the app did,
  // where a timer tick used to add up to 15 ms. FAST_MIN_MS only guards against a flood. The timer is the
  // fallback for everything else: the other packets when no car telemetry is flowing (menus, garage), UI
  // changes, and the idle / paused state.
  const FAST_MIN_MS = 8, SLOW_MIN_MS = 30;
  let sentPacketAt = -1, sentAt = 0, fastQueued = false;
  const send = (now) => {
    sentPacketAt = state.lastPacketAt; sentAt = now;
    refreshLink();
    state.sentAt = now;
    const msg = `data: ${JSON.stringify(state)}\n\n`;
    for (const c of clients) c.write(msg);
  };
  onCarData = () => {
    if (fastQueued || !clients.size) return;
    fastQueued = true;
    setImmediate(() => {
      fastQueued = false;
      const now = Date.now();
      if (clients.size && now - sentAt >= FAST_MIN_MS) send(now);
    });
  };
  setInterval(() => {
    if (!clients.size) return;
    const now = Date.now();
    if (now - sentAt < SLOW_MIN_MS) return;
    if (state.lastPacketAt === sentPacketAt && now - sentAt < 100) return;
    send(now);
  }, 8);

  server.listen(HTTP_PORT, '127.0.0.1', () => {
    console.log(`Overlay:  http://127.0.0.1:${HTTP_PORT}/   (works as an OBS Browser Source)`);
    console.log(`Control panel: http://127.0.0.1:${HTTP_PORT}/control`);
    if (!NO_OPEN) openControlPanel(`http://127.0.0.1:${HTTP_PORT}/control`);
  });

  if (DEMO) {
    console.log('DEMO mode: simulated data, the game is not read.');
    startDemo();
  } else {
    const udp = dgram.createSocket('udp4');
    udp.on('message', handlePacket);
    udp.on('error', (e) => { console.error('UDP error:', e.message); process.exit(1); });
    udp.bind(UDP_PORT, '0.0.0.0', () => {
      console.log(`Listening for UDP telemetry on port ${UDP_PORT}. In the game: IP 127.0.0.1, port ${UDP_PORT}.`);
    });
  }
}

module.exports = { state, handlePacket, refreshLink, updateUi, updateRadio, updateHaloLayout, updateHudScale, updateHudOffset, parseCarDamage,
  ownRequest, handleRequest };
