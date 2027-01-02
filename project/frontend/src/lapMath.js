// Lap maths shared by the live delta, the lap comparison and the time-loss ranking. Everything works on a
// "timeline": the points of a lap trace in distance order, each with the lap time (ms) at that distance.
//
// New traces carry the lap time of every point (t, from the game's lap clock). Traces recorded before that
// only have speed: their time is integrated from speed over distance. Lap distance is measured along the
// centre line while the car drives the racing line, so the raw integral runs a few per cent long, and not
// evenly round the lap. It is therefore pinned to what is known: zero at the line, the sector times at the
// two sector lines and the lap time at the end, and stretched in between (one factor per sector, `segs`).
// That is exact at the sector lines and good to a tenth or two inside a sector.
//
// What is left of the error is nearly the same for every lap of one driver, so it cancels when both laps are
// estimated - which is why a comparison never mixes the two kinds: `opts.estimate` builds a timeline from
// speed even when it has clock times, and `opts.segs` reuses the factors of the lap it is compared with (for a
// lap still in progress, which has no times to pin to). `exact` says which kind a timeline is. Either way t is
// the time since the car crossed the line, so two timelines can be compared at any distance.

const msOver = (metres, kph) => (Math.max(0, metres) / (Math.max(20, kph) / 3.6)) * 1000;   // never divide by a parked car

// "1:38.675" / "25.616" / 98675 -> ms
export function parseTime(v) {
  if (typeof v === 'number') return v;
  const m = /^(?:(\d+):)?(\d+(?:\.\d+)?)$/.exec(String(v || '').trim());
  return m ? Math.round(((Number(m[1]) || 0) * 60 + Number(m[2])) * 1000) : 0;
}

// what lapTimeline needs to pin a lap to its sector times: marks = { s2, s3 } (where sectors 2 and 3 start, m)
export function sectorsOf(lap, marks) {
  if (!lap || !marks) return null;
  const times = [parseTime(lap.sector1), parseTime(lap.sector2), parseTime(lap.sector3)];
  // the last sector is sometimes missing from the lap record; it is what is left of the lap
  if (!(times[2] > 0) && times[0] > 0 && times[1] > 0 && lap.time_ms > times[0] + times[1]) times[2] = lap.time_ms - times[0] - times[1];
  return { s2: Number(marks.s2), s3: Number(marks.s3), times };
}

function estimated(pts, lapTimeMs, trackLen, opts) {
  const n = pts.length;
  const raw = [msOver(pts[0].distance_m, pts[0].speed)];                       // line -> first point
  for (let i = 1; i < n; i++) raw.push(raw[i - 1] + msOver(pts[i].distance_m - pts[i - 1].distance_m, (pts[i - 1].speed + pts[i].speed) / 2));
  const first = pts[0], last = pts[n - 1];
  const rawAt = (d) => {
    if (d <= first.distance_m) return first.distance_m > 0 ? raw[0] * (d / first.distance_m) : 0;
    if (d >= last.distance_m) return raw[n - 1] + msOver(d - last.distance_m, last.speed);
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (pts[mid].distance_m <= d) lo = mid; else hi = mid; }
    const span = pts[hi].distance_m - pts[lo].distance_m;
    return raw[lo] + (raw[hi] - raw[lo]) * (span > 0 ? (d - pts[lo].distance_m) / span : 0);
  };
  const build = (marks) => {
    const segs = [];
    for (let i = 1; i < marks.length; i++) {
      const span = rawAt(marks[i][0]) - rawAt(marks[i - 1][0]);
      const k = span > 0 ? (marks[i][1] - marks[i - 1][1]) / span : 0;
      if (!(k > 0.85 && k < 1.15)) return null;                                // not a clean whole lap
      segs.push({ from: marks[i - 1][0], to: marks[i][0], k });
    }
    segs[segs.length - 1].to = Infinity;
    return segs;
  };
  let segs = opts.segs;
  if (!segs && lapTimeMs > 0) {
    const end = trackLen > 0 ? trackLen : last.distance_m;
    const sec = opts.sectors;
    const ok = sec && sec.s2 > 0 && sec.s3 > sec.s2 && end > sec.s3 && sec.times && sec.times[0] > 0 && sec.times[1] > 0
      && Math.abs(sec.times[0] + sec.times[1] + sec.times[2] - lapTimeMs) < 60;
    if (ok) segs = build([[0, 0], [sec.s2, sec.times[0]], [sec.s3, sec.times[0] + sec.times[1]], [end, lapTimeMs]]);
    if (!segs) segs = build([[0, 0], [end, lapTimeMs]]);
  }
  if (!segs) segs = [{ from: 0, to: Infinity, k: 1 }];
  const out = [];
  let j = 0, base = 0;                                                         // base: the time at segs[j].from
  for (let i = 0; i < n; i++) {
    const p = pts[i];
    while (j < segs.length - 1 && p.distance_m > segs[j].to) { base += (rawAt(segs[j].to) - rawAt(segs[j].from)) * segs[j].k; j++; }
    out.push({ d: p.distance_m, t: base + (raw[i] - rawAt(segs[j].from)) * segs[j].k, speed: p.speed, throttle: p.throttle, brake: p.brake, gear: p.gear });
  }
  return { pts: out, exact: false, segs, d0: out[0].d, d1: out[n - 1].d };
}

export function lapTimeline(points, lapTimeMs, trackLen, opts = {}) {
  const pts = (points || []).filter((p) => Number.isFinite(p.distance_m)).slice().sort((a, b) => a.distance_m - b.distance_m);
  if (pts.length < 2) return null;
  const exact = !opts.estimate && pts.filter((p) => p.t > 0).length >= pts.length * 0.9;
  if (!exact) return estimated(pts, lapTimeMs, trackLen, opts);
  const out = [];
  let t = pts[0].t || 0;
  for (const p of pts) {
    t = p.t > 0 ? Math.max(t, p.t) : t;
    out.push({ d: p.distance_m, t, speed: p.speed, throttle: p.throttle, brake: p.brake, gear: p.gear });
  }
  return { pts: out, exact: true, segs: null, d0: out[0].d, d1: out[out.length - 1].d };
}

// value of `key` at distance d (linear between the two points around it); null outside the trace
export function valueAt(tl, d, key = 't') {
  if (!tl || d < tl.d0 || d > tl.d1) return null;
  const pts = tl.pts;
  let lo = 0, hi = pts.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (pts[mid].d <= d) lo = mid; else hi = mid;
  }
  const a = pts[lo], b = pts[hi];
  const k = b.d > a.d ? (d - a.d) / (b.d - a.d) : 0;
  return a[key] + (b[key] - a[key]) * k;
}

// time lost (+) or gained (-) against the reference at every point of `tl`
export function deltaTrace(tl, ref) {
  if (!tl || !ref) return [];
  const from = Math.max(tl.d0, ref.d0), to = Math.min(tl.d1, ref.d1);
  const out = [];
  for (const p of tl.pts) {
    if (p.d < from || p.d > to) continue;
    out.push({ d: p.d, ms: p.t - valueAt(ref, p.d) });
  }
  return out;
}

// Where the lap lost time: the change of the delta across each corner (entry to exit, plus the run to the next
// corner's entry, where a poor exit shows). Largest loss first.
export function cornerLosses(tl, ref, corners) {
  const trace = deltaTrace(tl, ref);
  if (trace.length < 2 || !corners || !corners.length) return [];
  const at = (d) => {
    let lo = 0, hi = trace.length - 1;
    if (d <= trace[0].d) return trace[0].ms;
    if (d >= trace[hi].d) return trace[hi].ms;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (trace[mid].d <= d) lo = mid; else hi = mid; }
    const a = trace[lo], b = trace[hi];
    return a.ms + (b.ms - a.ms) * ((d - a.d) / Math.max(1e-6, b.d - a.d));
  };
  const list = corners
    .map((c) => ({ c, from: Number(c.nom_entry_dist ?? c.entry_dist), to: Number(c.nom_exit_dist ?? c.exit_dist) }))
    .filter((x) => Number.isFinite(x.from) && Number.isFinite(x.to))
    .sort((a, b) => a.from - b.from);
  return list
    .map((x, i) => {
      const end = i + 1 < list.length ? Math.max(x.to, list[i + 1].from) : x.to;
      return { turn: x.c.turn, name: x.c.name || `Turn ${x.c.turn}`, from: x.from, to: end, ms: at(end) - at(x.from) };
    })
    .sort((a, b) => b.ms - a.ms);
}

// the lap in progress against a reference lap: delta now and the lap time it is heading for
export function liveDelta(currentPoints, ref, refLapMs) {
  if (!ref || !currentPoints || currentPoints.length < 2) return null;
  // Where the car is now is the newest point, not the farthest one: on lap 1 of a race the trace opens on the
  // grid, a few metres before the line, where lap distance still reads like the end of a lap. Those go.
  const now = currentPoints[currentPoints.length - 1].distance_m;
  const sofar = currentPoints.filter((p) => p.distance_m <= now);
  // like with like: against an estimated reference the lap in progress is estimated the same way
  const tl = ref.exact ? lapTimeline(sofar, 0) : lapTimeline(sofar, 0, 0, { estimate: true, segs: ref.segs });
  if (!tl || tl.exact !== ref.exact) return null;
  const last = tl.pts[tl.pts.length - 1];
  if (last.d <= ref.d0 + 50 || last.d > ref.d1) return null;
  const refAt = valueAt(ref, last.d);
  if (refAt == null) return null;
  const ms = last.t - refAt;      // both are time since the line
  return { ms, d: last.d, predicted: refLapMs > 0 ? refLapMs + ms : null, progress: (last.d - ref.d0) / Math.max(1, ref.d1 - ref.d0) };
}

// the values of a list that are numbers ([] for no list): Math.max(...[]) is -Infinity, and one "-" makes it NaN
export const numbersOf = (list) => (Array.isArray(list) ? list.filter(Number.isFinite) : []);

// The top of a chart's scale: the usual one, or, when the trace goes past it, its peak rounded up to the next `step`.
export function scaleTop(usual, values, step = 20) {
  const seen = numbersOf(values);
  const peak = seen.length ? Math.max(...seen) : 0;
  return peak > usual ? Math.ceil(peak / step) * step : usual;
}

export const fmtDelta = (ms, digits = 3) => `${ms > 0 ? '+' : ms < 0 ? '−' : '±'}${(Math.abs(ms) / 1000).toFixed(digits)}`;

// A lap can be compared only if its trace runs from the line to the line. The lap during which the app was
// started (or the game was connected) has a time but only part of a trace.
const extents = new WeakMap();   // trace -> [first, last] distance: a finished trace does not change, and this is asked on every draw
function extentOf(pts) {
  let e = extents.get(pts);
  if (!e || e[2] !== pts.length) {
    let lo = Infinity, hi = -Infinity;
    for (const p of pts) { if (p.distance_m < lo) lo = p.distance_m; if (p.distance_m > hi) hi = p.distance_m; }
    e = [lo, hi, pts.length];
    extents.set(pts, e);
  }
  return e;
}

export function coversLap(lap, trackLen) {
  const pts = lap && lap.telemetry_points;
  if (!lap || !(lap.time_ms > 0) || !pts || pts.length < 30) return false;
  const [lo, hi] = extentOf(pts);
  return lo < 200 && (!(trackLen > 0) || hi > trackLen - 200);
}

// ---- Which laps count. One reading for every view (summary, pace chart, lap list, the lap a view opens on,
// the comparison): a lap list also holds the lap the recording stopped in, which has only the lap clock at that
// moment (e.g. 0:18.0), and laps the game deleted for track limits.
//
// `sectors` is the game's own sector table of the car (sector_history: one row per timed lap, { lap,
// lap_time_ms, sector1_ms..sector3_ms, valid }). A replayed lap carries its sector times itself; a lap driven
// live does not, and is looked up there.

export const lapMs = (lap) => (lap && lap.time_ms > 0 ? lap.time_ms : parseTime(lap && lap.time));

const gameRow = (lap, sectors) => (sectors || []).find((h) => String(h.lap) === String(lap.lap));

// A lap that counts in the lap times: all three sectors of it were timed (by its own record, or in the game's
// table), or its trace runs from line to line.
export function isCompleteLap(lap, trackLen, sectors) {
  if (!lap) return false;
  const ms = lapMs(lap);
  if (!(ms > 0)) return false;
  const s = [lap.sector1, lap.sector2, lap.sector3].map(parseTime);
  if (s.every((v) => v > 0) && Math.abs(s[0] + s[1] + s[2] - ms) < 100) return true;
  const h = gameRow(lap, sectors);
  // the row must be this lap and not one with the same number (a restarted session): the lap time says so
  if (h && h.sector1_ms > 0 && h.sector2_ms > 0 && h.sector3_ms > 0 && !(h.lap_time_ms > 0 && Math.abs(h.lap_time_ms - ms) >= 100)) return true;
  return trackLen > 0 && coversLap({ ...lap, time_ms: ms }, trackLen);   // without the track length a trace cannot say where the lap ended
}

// false for a lap the game deleted (track limits): it has a time, and is never the best lap
export function isValidLap(lap, sectors) {
  if (!lap || (lap.flags && lap.flags.invalid)) return false;
  const h = gameRow(lap, sectors);
  return !(h && h.valid === false);
}

// Every lap of the list, read once: { lap: the record, n, done, valid, ms (0 for an unfinished lap), s: the
// three sector times in ms (0 = not timed) }, the finished ones (`done`) and the best of them (`best`: the
// fastest lap that is finished and valid, or null).
export function readLaps(laps, trackLen, sectors) {
  const rows = (laps || []).map((lap) => {
    const done = isCompleteLap(lap, trackLen, sectors);
    const own = [lap.sector1, lap.sector2, lap.sector3].map(parseTime);
    const h = own.every((v) => v > 0) ? null : gameRow(lap, sectors);
    const s = h ? [h.sector1_ms, h.sector2_ms, h.sector3_ms].map((v) => (v > 0 ? v : 0)) : own;
    return { lap, n: lap.lap, done, valid: isValidLap(lap, sectors), ms: done ? lapMs(lap) : 0, s };
  });
  const done = rows.filter((r) => r.done);
  let best = null;
  for (const r of done) if (r.valid && (!best || r.ms < best.ms)) best = r;
  return { rows, done, best };
}

export const completeLaps = (laps, trackLen, sectors) => readLaps(laps, trackLen, sectors).done.map((r) => r.lap);

/** The lap to show when none was picked: the latest finished one (not the lap a recording stopped in); before there
 *  is one, the latest with corners passed, or the last. */
export function newestLap(laps, trackLen, sectors) {
  const done = completeLaps(laps, trackLen, sectors);
  const passed = laps.filter((l) => l.corners && l.corners.some((c) => c.passed && c.entry_speed !== '-'));
  const from = done.length > 0 ? done : passed.length > 0 ? passed : laps;
  return from[from.length - 1].lap;
}

const CLEAN_FACTOR = 1.05;   // a lap more than 5 % off the best (lap 1, pit laps, a spin) is left out of the pace figures

// The figures of the lap summary, from finished laps only: null until there is one. rows: { lap: the lap
// number, ms, s, valid }. `best` is the fastest valid lap; while every finished lap is one the game deleted, the
// fastest of those, so a driver with a time on the lap list is not told to finish a lap first.
export function summariseLaps(laps, sectors, trackLen) {
  const read = readLaps(laps, trackLen, sectors);
  const top = read.best || read.done.reduce((a, r) => (!a || r.ms < a.ms ? r : a), null);
  if (!top) return null;
  const rows = read.done.map((r) => ({ lap: r.n, ms: r.ms, s: r.s, valid: r.valid }));
  const best = rows.find((r) => r.lap === top.n);
  const last = rows[rows.length - 1];
  const clean = rows.filter((r) => r.ms <= best.ms * CLEAN_FACTOR);
  const avg = clean.reduce((t, r) => t + r.ms, 0) / clean.length;
  const sd = clean.length > 1 ? Math.sqrt(clean.reduce((t, r) => t + (r.ms - avg) ** 2, 0) / (clean.length - 1)) : null;
  const counted = read.best ? rows.filter((r) => r.valid) : rows;
  const bestSectors = [0, 1, 2].map((k) => {
    const v = counted.map((r) => r.s[k]).filter((x) => x > 0);
    return v.length ? Math.min(...v) : null;
  });
  const theo = bestSectors.every(Boolean) ? bestSectors[0] + bestSectors[1] + bestSectors[2] : null;
  return { rows, best, last, clean, avg, sd, theo };
}

// the reference of the live delta and the comparison: the fastest valid lap whose trace covers the lap; while
// there is no valid one, the fastest lap whose trace does (as in summariseLaps)
export function bestLapOf(laps, trackLen, sectors) {
  let best = null, any = null;
  for (const lap of laps || []) {
    if (!coversLap(lap, trackLen)) continue;
    if (!any || lap.time_ms < any.time_ms) any = lap;
    if (isValidLap(lap, sectors) && (!best || lap.time_ms < best.time_ms)) best = lap;
  }
  return best || any;
}

// two laps as timelines of the same kind (see lapTimeline): both exact, or both estimated from speed
export function lapPair(lapA, lapB, trackLen, marks) {
  const make = (lap, estimate, pin = true, sectors = sectorsOf(lap, marks)) => (lap ? lapTimeline(lap.telemetry_points, lap.time_ms, trackLen, { estimate, sectors: pin ? sectors : null }) : null);
  // a lap with clock times knows its own sector times, whether or not the lap record lists them
  const clocked = (lap, tl) => {
    const t2 = marks ? valueAt(tl, Number(marks.s2)) : null, t3 = marks ? valueAt(tl, Number(marks.s3)) : null;
    return t2 > 0 && t3 > t2 && lap.time_ms > t3 ? { s2: Number(marks.s2), s3: Number(marks.s3), times: [t2, t3 - t2, lap.time_ms - t3] } : sectorsOf(lap, marks);
  };
  let a = make(lapA, false), b = make(lapB, false);
  if (a && b && a.exact !== b.exact) {
    if (a.exact) a = make(lapA, true, true, clocked(lapA, a)); else b = make(lapB, true, true, clocked(lapB, b));
  }
  // and the same pinning for both: if only one of them has usable sector times, neither uses them
  if (a && b && !a.exact && !b.exact && a.segs.length !== b.segs.length) { a = make(lapA, true, false); b = make(lapB, true, false); }
  return [a, b];
}
