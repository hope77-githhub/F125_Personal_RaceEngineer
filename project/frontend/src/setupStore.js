// The choices of the start screen, remembered between runs in this browser (like the dashboard's last tab).
// Which replay to play is not remembered: recordings come and go.

const KEY = 'setup';
const DEFAULTS = { port: 20777, tts: true, units: 'metric', updateRate: 60, voice: 'redbull', language: 'ko', replaySpeed: 2.0 };
const VALID = {
  port: (v) => Number.isInteger(v) && v >= 1 && v <= 65535,
  tts: (v) => typeof v === 'boolean',
  units: (v) => v === 'metric' || v === 'imperial',
  updateRate: (v) => v === 30 || v === 60,
  voice: (v) => v === 'redbull',
  language: (v) => v === 'ko' || v === 'en',
  replaySpeed: (v) => [1, 2, 4, 8].includes(v),
};

// the port field as it was typed -> the port, or null when that is not a whole number from 1 to 65535
export function readPort(text) {
  const typed = String(text == null ? '' : text).trim();
  const port = /^\d+$/.test(typed) ? Number(typed) : NaN;
  return VALID.port(port) ? port : null;
}

export function loadSetup() {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (_) { /* no storage, or not ours */ }
  return Object.fromEntries(Object.entries(DEFAULTS).map(([k, v]) => [k, VALID[k](saved[k]) ? saved[k] : v]));
}

// changes: some of the choices; the others stay as they were. A value that cannot be used (an empty port field)
// is not saved.
export function saveSetup(changes) {
  const next = { ...loadSetup() };
  for (const [k, v] of Object.entries(changes)) if (VALID[k] && VALID[k](v)) next[k] = v;
  try { localStorage.setItem(KEY, JSON.stringify(next)); } catch (_) { /* private window: not remembered */ }
  return next;
}
