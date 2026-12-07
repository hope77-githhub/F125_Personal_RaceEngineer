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

export const fmtDelta = (ms, digits = 3) => `${ms > 0 ? '+' : ms < 0 ? '−' : '±'}${(Math.abs(ms) / 1000).toFixed(digits)}`;

// A lap can be compared only if its trace runs from the line to the line. The lap during which the app was
// started (or the game was connected) has a time but only part of a trace.
export function coversLap(lap, trackLen) {
  const pts = lap && lap.telemetry_points;
  if (!lap || !(lap.time_ms > 0) || !pts || pts.length < 30) return false;
  let lo = Infinity, hi = -Infinity;
  for (const p of pts) { if (p.distance_m < lo) lo = p.distance_m; if (p.distance_m > hi) hi = p.distance_m; }
  return lo < 200 && (!(trackLen > 0) || hi > trackLen - 200);
}

export function bestLapOf(laps, trackLen) {
  let best = null;
  for (const lap of laps || []) {
    if (!coversLap(lap, trackLen)) continue;
    if (!best || lap.time_ms < best.time_ms) best = lap;
  }
  return best;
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
