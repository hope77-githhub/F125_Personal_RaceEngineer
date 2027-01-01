import React, { useMemo, useState } from 'react';
import { bestLapOf, completeLaps, cornerLosses, coversLap, deltaTrace, fmtDelta, lapPair, valueAt } from './lapMath';
import { msToLapTime } from './LapSummary';
import { useWidth } from './useWidth';

// Lap comparison: one lap laid over a reference lap on a distance axis - speed, the running time difference,
// throttle and brake - with the corners ranked by the time they cost. This is the view that answers "where
// did the time go?": the ranking names the corners, the traces show what was different there.
//
// Two series: this lap (blue) and the reference (orange), validated for colour-blind separation; both are
// named in the legend and at the end of the speed line. Each measure has its own panel on one shared distance
// axis (never two scales in one plot), and one crosshair reads all four.

const TEXT = {
  ko: {
    title: '랩 비교', lap: '비교할 랩', ref: '기준 랩', lapN: (n) => `${n}랩`,
    best: '베스트', need: '완주한 랩이 2개 이상 있으면 랩을 겹쳐서 비교할 수 있어요.', same: '기준 랩과 같은 랩이에요. 다른 랩을 골라 주세요.',
    lost: '시간을 가장 많이 잃은 코너', gained: '가장 많이 번 코너', none: '기준 랩보다 느린 코너가 없어요.',
    speed: '속도', delta: '기준 랩 대비 시간', throttle: '스로틀', brake: '브레이크', slower: '느림', faster: '빠름',
    dist: '거리', total: '랩 타임 차이', apex: '에이펙스', exit: '탈출', entry: '진입', brakeEarly: (m) => `브레이킹 ${m} m 일찍`,
    brakeLate: (m) => `브레이킹 ${m} m 늦게`, estimate: '추정값 · ±0.2초',
    table: '코너별 손익 표', turn: '코너', loss: '손익', show: '차트에서 보기',
  },
  en: {
    title: 'Lap comparison', lap: 'Lap', ref: 'Reference', lapN: (n) => `Lap ${n}`,
    best: 'best', need: 'With two or more completed laps you can lay one over another here.', same: 'This is the reference lap itself. Pick another lap.',
    lost: 'Corners that cost the most time', gained: 'Biggest gain', none: 'No corner slower than the reference.',
    speed: 'Speed', delta: 'Time against the reference', throttle: 'Throttle', brake: 'Brake', slower: 'slower', faster: 'faster',
    dist: 'Distance', total: 'Lap time difference', apex: 'apex', exit: 'exit', entry: 'entry', brakeEarly: (m) => `braked ${m} m earlier`,
    brakeLate: (m) => `braked ${m} m later`, estimate: 'Estimated · ±0.2 s',
    table: 'Gain and loss by corner', turn: 'Corner', loss: 'Gain / loss', show: 'Show on the chart',
  },
};

const L = 54, R = 64, GAP = 10, TITLE = 18;
const PANELS = [
  { key: 'speed', h: 150 },
  { key: 'delta', h: 96 },
  { key: 'throttle', h: 56 },
  { key: 'brake', h: 56 },
];

const pathOf = (pts, x, y, key) => pts.map((p, i) => `${i ? 'L' : 'M'}${x(p.d).toFixed(1)} ${y(p[key]).toFixed(1)}`).join(' ');

// what was different in a corner, in the driver's words: the two largest of apex / exit speed and braking point
function cornerHints(a, b, t, unit, k = 1) {
  if (!a || !b) return [];
  const hints = [];
  const speed = (label, key) => {
    const d = (Number(a[key]) - Number(b[key])) * k;
    if (Number.isFinite(d) && Math.abs(d) >= 2) hints.push({ w: Math.abs(d), text: `${label} ${d > 0 ? '+' : '−'}${Math.abs(Math.round(d))} ${unit}` });
  };
  speed(t.apex, 'apex_speed'); speed(t.exit, 'exit_speed'); speed(t.entry, 'entry_speed');
  const bp = Number(a.brake_point) - Number(b.brake_point);
  if (a.brake_point != null && b.brake_point != null && Number.isFinite(bp) && Math.abs(bp) >= 5)
    hints.push({ w: Math.abs(bp) / 2, text: bp < 0 ? t.brakeEarly(Math.abs(Math.round(bp))) : t.brakeLate(Math.round(bp)) });
  return hints.sort((p, q) => q.w - p.w).slice(0, 2).map((h) => h.text);
}

export default function LapCompare({ laps, sectors, selectedLap, currentLap, trackLength, sectorStarts, language, speedUnit = 'km/h', speedFactor = 1 }) {
  const k = speedFactor;   // traces are in km/h; k turns them into the unit on screen
  const t = TEXT[language === 'en' ? 'en' : 'ko'];
  // finished laps (as everywhere on the page) whose trace also runs from line to line
  const usable = useMemo(() => completeLaps(laps, trackLength, sectors).filter((l) => coversLap(l, trackLength)), [laps, trackLength, sectors]);
  const best = useMemo(() => bestLapOf(usable, trackLength, sectors), [usable, trackLength, sectors]);
  const [lapPick, setLapPick] = useState(null);
  const [refPick, setRefPick] = useState(null);
  const [hover, setHover] = useState(null);     // distance under the pointer
  const [plot, W] = useWidth(960);
  const [zone, setZone] = useState(null);       // corner picked from the ranking: { from, to, turn }

  const refLap = usable.find((l) => String(l.lap) === String(refPick)) || best || usable[0];   // no valid lap yet: still a lap to lay the other over
  // the lap being judged: picked here, else the lap selected in the list, else the lap just finished (the latest
  // one before the lap in progress) that is not the reference
  const before = [...usable].reverse().filter((l) => l !== refLap);
  const fallback = before.find((l) => !(currentLap > 0) || l.lap < currentLap) || before[0];
  const lap = usable.find((l) => String(l.lap) === String(lapPick))
    || (selectedLap && selectedLap !== refLap && usable.includes(selectedLap) ? selectedLap : fallback);

  const s2 = sectorStarts?.s2, s3 = sectorStarts?.s3;
  const [a, b] = useMemo(() => lapPair(lap, refLap, trackLength, { s2, s3 }), [lap, refLap, trackLength, s2, s3]);
  const trace = useMemo(() => deltaTrace(a, b), [a, b]);
  const losses = useMemo(() => cornerLosses(a, b, lap ? lap.corners : []), [a, b, lap]);

  if (usable.length < 2 || !lap || !refLap) {
    return <><h2 className="card-title lapcmp-title">{t.title}</h2><div className="lap-summary-empty">{t.need}</div></>;
  }

  const picker = (value, onChange, label) => (
    <label className="lapcmp-pick">
      <span>{label}</span>
      <select value={String(value.lap)} onChange={(e) => { onChange(e.target.value); setZone(null); }}>
        {usable.map((l) => (
          <option key={l.lap} value={String(l.lap)}>
            {t.lapN(l.lap)} · {msToLapTime(l.time_ms)}{l === best ? ` (${t.best})` : ''}
          </option>
        ))}
      </select>
    </label>
  );
  const head = (
    <div className="lapcmp-head">
      <h2 className="card-title">{t.title}</h2>
      <div className="lapcmp-picks">
        {picker(lap, setLapPick, t.lap)}
        {picker(refLap, setRefPick, t.ref)}
      </div>
    </div>
  );
  if (lap === refLap || !a || !b || trace.length < 2) return <div className="lapcmp">{head}<div className="lap-summary-empty">{t.same}</div></div>;

  // ---- geometry: four panels on one distance axis
  const d0 = Math.min(a.d0, b.d0), d1 = Math.max(a.d1, b.d1);
  const x = (d) => L + ((d - d0) / Math.max(1, d1 - d0)) * (W - L - R);
  let top = 4;
  const box = {};
  for (const p of PANELS) { box[p.key] = { ty: top, y0: top + TITLE, y1: top + TITLE + p.h }; top += TITLE + p.h + GAP; }
  const H = top + 14;
  const vStep = k < 1 ? 40 : 50;
  const vMax = Math.ceil((Math.max(...a.pts.map((p) => p.speed), ...b.pts.map((p) => p.speed)) * k) / vStep) * vStep;
  const dAbs = Math.max(0.2, ...trace.map((p) => Math.abs(p.ms) / 1000));
  const dMax = Math.ceil(dAbs * 5) / 5;
  const yIn = (key, lo, hi) => (v) => box[key].y1 - ((Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * (box[key].y1 - box[key].y0);
  const ySpeedU = yIn('speed', 0, vMax), ySpeed = (v) => ySpeedU(v * k), yDelta = yIn('delta', -dMax, dMax), yThr = yIn('throttle', 0, 100), yBrk = yIn('brake', 0, 100);
  const zeroY = yDelta(0);
  const deltaLine = trace.map((p, i) => `${i ? 'L' : 'M'}${x(p.d).toFixed(1)} ${yDelta(p.ms / 1000).toFixed(1)}`).join(' ');
  const deltaArea = `${deltaLine} L${x(trace[trace.length - 1].d).toFixed(1)} ${zeroY.toFixed(1)} L${x(trace[0].d).toFixed(1)} ${zeroY.toFixed(1)} Z`;
  const corners = (lap.corners || []).filter((c) => Number.isFinite(Number(c.nom_apex_dist ?? c.apex_dist)))
    .sort((p, q) => Number(p.nom_apex_dist ?? p.apex_dist) - Number(q.nom_apex_dist ?? q.apex_dist));
  // corner numbers along the bottom: every corner gets its tick, a number only where there is room for it
  let lastLabel = -99;
  const cornerTicks = corners.map((c) => {
    const cx = x(Number(c.nom_apex_dist ?? c.apex_dist));
    const label = cx - lastLabel >= 17;
    if (label) lastLabel = cx;
    return { turn: c.turn, cx, label };
  });
  // the two line-end labels sit at the ends of their lines, pushed apart when the lines end together
  let endA = ySpeed(a.pts[a.pts.length - 1].speed), endB = ySpeed(b.pts[b.pts.length - 1].speed);
  if (Math.abs(endA - endB) < 15) { const mid = (endA + endB) / 2, up = endA <= endB ? -1 : 1; endA = mid + up * 7.5; endB = mid - up * 7.5; }
  const marks = [{ d: Number(s2), label: 'S2' }, { d: Number(s3), label: 'S3' }].filter((m) => m.d > d0 && m.d < d1);
  const lost = losses.filter((c) => c.ms > 20).slice(0, 3);
  const gain = losses.length && losses[losses.length - 1].ms < -20 ? losses[losses.length - 1] : null;
  const refCorner = (turn) => (refLap.corners || []).find((c) => c.turn === turn);
  const lapCorner = (turn) => (lap.corners || []).find((c) => c.turn === turn);
  const totalMs = lap.time_ms - refLap.time_ms;

  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    setHover(px < L || px > W - R ? null : d0 + ((px - L) / (W - L - R)) * (d1 - d0));
  };
  const hv = hover == null ? null : {
    d: hover, x: x(hover),
    a: { speed: valueAt(a, hover, 'speed'), throttle: valueAt(a, hover, 'throttle'), brake: valueAt(a, hover, 'brake') },
    b: { speed: valueAt(b, hover, 'speed'), throttle: valueAt(b, hover, 'throttle'), brake: valueAt(b, hover, 'brake') },
    ms: valueAt(a, hover) != null && valueAt(b, hover) != null ? valueAt(a, hover) - valueAt(b, hover) : null,
    turn: corners.find((c) => hover >= Number(c.nom_entry_dist ?? c.entry_dist) && hover <= Number(c.nom_exit_dist ?? c.exit_dist)),
  };
  const num = (v, unit = '') => (v == null ? '—' : `${Math.round(v)}${unit}`);
  const card = (c, kind) => {
    const hints = cornerHints(lapCorner(c.turn), refCorner(c.turn), t, speedUnit, k);
    const on = zone && zone.turn === c.turn;
    return (
      <button key={`${kind}-${c.turn}`} type="button" className={`lapcmp-card ${kind} ${on ? 'on' : ''}`}
        onClick={() => setZone(on ? null : c)} title={t.show} aria-pressed={!!on}>
        <span className="lapcmp-card-turn">T{c.turn}</span>
        <span className="lapcmp-card-ms mono-num">{fmtDelta(c.ms)}</span>
        <span className="lapcmp-card-hint">{hints.length ? hints.join(' · ') : c.name}</span>
      </button>
    );
  };

  return (
    <div className="lapcmp">
      {head}
      <div className="lapcmp-rank">
        <div className="lapcmp-total">
          <div className="lap-tile-label">{t.total}</div>
          <div className="lapcmp-total-value mono-num">{fmtDelta(totalMs)}</div>
          <div className="lap-tile-note">{t.lapN(lap.lap)} {msToLapTime(lap.time_ms)} · {t.ref} {msToLapTime(refLap.time_ms)}</div>
        </div>
        <div className="lapcmp-cards">
          <div className="lap-tile-label">{t.lost}</div>
          <div className="lapcmp-card-row">
            {lost.length ? lost.map((c) => card(c, 'lost')) : <span className="lap-tile-note">{t.none}</span>}
            {gain && <span className="lapcmp-gain-label">{t.gained}</span>}
            {gain && card(gain, 'gain')}
          </div>
        </div>
      </div>

      <div className="lapcmp-legend">
        <span><i className="sw a" />{t.lapN(lap.lap)} · {msToLapTime(lap.time_ms)}</span>
        <span><i className="sw b" />{t.ref} · {t.lapN(refLap.lap)} · {msToLapTime(refLap.time_ms)}</span>
      </div>
      <div className="lapcmp-plot" ref={plot}>
        <svg viewBox={`0 0 ${W} ${H}`} height={H} role="img" aria-label={t.title} onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
          <defs>
            <clipPath id="lapcmp-up"><rect x={L} y={box.delta.y0} width={W - L - R} height={zeroY - box.delta.y0} /></clipPath>
            <clipPath id="lapcmp-down"><rect x={L} y={zeroY} width={W - L - R} height={box.delta.y1 - zeroY} /></clipPath>
          </defs>
          {zone && <rect x={x(zone.from)} y={4} width={Math.max(2, x(zone.to) - x(zone.from))} height={H - 22} className="lapcmp-zone" />}
          {PANELS.map((p) => (
            <g key={p.key}>
              <line x1={L} x2={W - R} y1={box[p.key].y1} y2={box[p.key].y1} className="lap-pace-grid" />
              <text x={L} y={box[p.key].ty} className="lapcmp-panel-title">{t[p.key]}{p.key === 'speed' ? ` (${speedUnit})` : ''}</text>
            </g>
          ))}
          {/* speed */}
          {[vMax / 2, vMax].map((v) => (
            <g key={v}>
              <line x1={L} x2={W - R} y1={ySpeedU(v)} y2={ySpeedU(v)} className="lap-pace-grid" />
              <text x={L - 8} y={ySpeedU(v) + 4} textAnchor="end" className="lap-pace-axis">{v}</text>
            </g>
          ))}
          <path d={pathOf(b.pts, x, ySpeed, 'speed')} className="lapcmp-line b" />
          <path d={pathOf(a.pts, x, ySpeed, 'speed')} className="lapcmp-line a" />
          <text x={W - R + 6} y={endA + 4} className="lapcmp-end a">{t.lapN(lap.lap)}</text>
          <text x={W - R + 6} y={endB + 4} className="lapcmp-end b">{t.ref}</text>
          {marks.map((m) => (
            <g key={m.label}>
              <line x1={x(m.d)} x2={x(m.d)} y1={box.speed.y0} y2={H - 20} className="lapcmp-sector" />
              <text x={x(m.d) + 4} y={box.speed.ty} className="lapcmp-panel-title">{m.label}</text>
            </g>
          ))}
          {/* running delta: above the line = slower than the reference */}
          <path d={deltaArea} className="lapcmp-area slow" clipPath="url(#lapcmp-up)" />
          <path d={deltaArea} className="lapcmp-area fast" clipPath="url(#lapcmp-down)" />
          <line x1={L} x2={W - R} y1={zeroY} y2={zeroY} className="lapcmp-zero" />
          <path d={deltaLine} className="lapcmp-delta" />
          <text x={L - 8} y={yDelta(dMax) + 9} textAnchor="end" className="lap-pace-axis">+{dMax.toFixed(1)}</text>
          <text x={L - 8} y={zeroY + 4} textAnchor="end" className="lap-pace-axis">0</text>
          <text x={L - 8} y={yDelta(-dMax)} textAnchor="end" className="lap-pace-axis">−{dMax.toFixed(1)}</text>
          <text x={W - R + 6} y={yDelta(dMax) + 10} className="lapcmp-side">↑ {t.slower}</text>
          <text x={W - R + 6} y={yDelta(-dMax) - 2} className="lapcmp-side">↓ {t.faster}</text>
          {/* pedals */}
          <path d={pathOf(b.pts, x, yThr, 'throttle')} className="lapcmp-line b thin" />
          <path d={pathOf(a.pts, x, yThr, 'throttle')} className="lapcmp-line a thin" />
          <path d={pathOf(b.pts, x, yBrk, 'brake')} className="lapcmp-line b thin" />
          <path d={pathOf(a.pts, x, yBrk, 'brake')} className="lapcmp-line a thin" />
          {/* corners along the bottom */}
          {cornerTicks.map((c) => (
            <g key={c.turn}>
              <line x1={c.cx} x2={c.cx} y1={H - 20} y2={H - 15} className="lap-pace-cross" />
              {c.label && <text x={c.cx} y={H - 3} textAnchor="middle" className="lap-pace-axis">{c.turn}</text>}
            </g>
          ))}
          {hv && <line x1={hv.x} x2={hv.x} y1={4} y2={H - 20} className="lapcmp-cross" />}
          {hv && hv.a.speed != null && <circle cx={hv.x} cy={ySpeed(hv.a.speed)} r={4.5} className="lapcmp-dot a" />}
          {hv && hv.b.speed != null && <circle cx={hv.x} cy={ySpeed(hv.b.speed)} r={4.5} className="lapcmp-dot b" />}
          {hv && hv.ms != null && <circle cx={hv.x} cy={yDelta(hv.ms / 1000)} r={4.5} className="lapcmp-dot d" />}
        </svg>
        {hv && (
          <div className={`lapcmp-tip ${hv.x > W * 0.62 ? 'left' : ''}`} style={{ left: `${(hv.x / W) * 100}%` }}>
            <div className="lapcmp-tip-head">{hv.turn ? `T${hv.turn.turn} · ` : ''}{Math.round(hv.d)} m</div>
            <table>
              <thead><tr><th /><th><i className="sw a" />{t.lapN(lap.lap)}</th><th><i className="sw b" />{t.ref}</th></tr></thead>
              <tbody>
                <tr><th scope="row">{t.speed}</th><td className="mono-num">{num(hv.a.speed == null ? null : hv.a.speed * k)}</td><td className="mono-num">{num(hv.b.speed == null ? null : hv.b.speed * k)}</td></tr>
                <tr><th scope="row">{t.throttle}</th><td className="mono-num">{num(hv.a.throttle, '%')}</td><td className="mono-num">{num(hv.b.throttle, '%')}</td></tr>
                <tr><th scope="row">{t.brake}</th><td className="mono-num">{num(hv.a.brake, '%')}</td><td className="mono-num">{num(hv.b.brake, '%')}</td></tr>
                <tr><th scope="row">{t.delta}</th><td className="mono-num" colSpan={2}>{hv.ms == null ? '—' : fmtDelta(hv.ms)}</td></tr>
              </tbody>
            </table>
          </div>
        )}
      </div>
      {(!a.exact || !b.exact) && <p className="lapcmp-note">{t.estimate}</p>}
      <details className="lap-pace-table">
        <summary>{t.table}</summary>
        <table>
          <tbody>
            {[...losses].sort((p, q) => p.turn - q.turn).map((c) => (
              <tr key={c.turn}>
                <th scope="row">T{c.turn}</th>
                <td className="mono-num">{fmtDelta(c.ms)}</td>
                <td>{cornerHints(lapCorner(c.turn), refCorner(c.turn), t, speedUnit, k).join(' · ')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}
