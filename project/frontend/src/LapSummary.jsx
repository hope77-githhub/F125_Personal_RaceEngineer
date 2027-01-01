import React, { useMemo, useState } from 'react';
import { useWidth } from './useWidth';

// Lap summary for the lap analysis tab: the numbers a driver asks for after a run (best, last, average pace,
// theoretical best, consistency) and the pace lap by lap. Everything is worked out from the lap history the
// backend already sends ({ lap, time: "1:38.675", sector1..3 }) and the game's own sector table; nothing here is
// estimated.

const TEXT = {
  ko: {
    title: '랩 요약', best: '베스트 랩', last: '최근 랩', avg: '평균 페이스', theo: '이론상 베스트', cons: '일관성',
    lapN: (n) => `${n}랩`, vsBest: '베스트 대비', cleanLaps: (n) => `${n}랩 평균`,
    theoNote: '가장 빠른 섹터 3개의 합', theoGain: (s) => `베스트보다 ${s}초 빠름`, theoSame: '베스트 랩과 같아요',
    pace: '랩별 페이스',
    off: (s) => `범위 밖 (+${s}초)`, none: '완주한 랩이 생기면 여기에 요약이 나와요.', bestTag: '베스트',
    table: '랩별 기록 표',
  },
  en: {
    title: 'Lap summary', best: 'Best lap', last: 'Last lap', avg: 'Average pace', theo: 'Theoretical best', cons: 'Consistency',
    lapN: (n) => `Lap ${n}`, vsBest: 'vs best', cleanLaps: (n) => `${n}-lap average`,
    theoNote: 'Sum of the three best sectors', theoGain: (s) => `${s}s faster than the best lap`, theoSame: 'Same as the best lap',
    pace: 'Pace by lap',
    off: (s) => `off the scale (+${s}s)`, none: 'The summary appears once a lap is completed.', bestTag: 'Best',
    table: 'Lap times table',
  },
};

// "1:38.675" / "38.675" -> ms (null when it is not a time)
export function lapTimeToMs(v) {
  const m = /^(?:(\d+):)?(\d{1,2})\.(\d{1,3})$/.exec(String(v == null ? '' : v).trim());
  if (!m) return null;
  const ms = (Number(m[1] || 0) * 60 + Number(m[2])) * 1000 + Number(m[3].padEnd(3, '0'));
  return ms > 0 ? ms : null;
}

export function msToLapTime(ms) {
  if (!Number.isFinite(ms) || ms <= 0) return '-';
  const r = Math.round(ms);
  const m = Math.floor(r / 60000);
  const s = (r % 60000) / 1000;
  return `${m}:${s.toFixed(3).padStart(6, '0')}`;
}

const CLEAN_FACTOR = 1.05;   // a lap more than 5 % off the best (lap 1, pit laps, a spin) is left out of the pace figures

// A replayed lap carries its own sector times; a lap driven live does not, so those come from the sector table the
// game sends (`sectors`: one row per lap).
export function summariseLaps(laps, sectors) {
  const rows = (laps || [])
    .map((l) => {
      const own = [l.sector1, l.sector2, l.sector3].map(lapTimeToMs);
      const game = own.every(Boolean) ? null : (sectors || []).find((h) => h.lap === l.lap);
      return { lap: l.lap, ms: lapTimeToMs(l.time), s: game ? [game.sector1_ms, game.sector2_ms, game.sector3_ms] : own };
    })
    .filter((r) => r.ms);
  if (!rows.length) return null;
  const best = rows.reduce((a, b) => (b.ms < a.ms ? b : a));
  const last = rows[rows.length - 1];
  const clean = rows.filter((r) => r.ms <= best.ms * CLEAN_FACTOR);
  const avg = clean.reduce((t, r) => t + r.ms, 0) / clean.length;
  const sd = clean.length > 1 ? Math.sqrt(clean.reduce((t, r) => t + (r.ms - avg) ** 2, 0) / (clean.length - 1)) : null;
  const bestSectors = [0, 1, 2].map((k) => {
    const v = rows.map((r) => r.s[k]).filter(Boolean);
    return v.length ? Math.min(...v) : null;
  });
  const theo = bestSectors.every(Boolean) ? bestSectors[0] + bestSectors[1] + bestSectors[2] : null;
  return { rows, best, last, clean, avg, sd, theo };
}

function Tile({ label, value, note, tone }) {
  return (
    <div className="lap-tile">
      <div className="lap-tile-label">{label}</div>
      <div className={`lap-tile-value mono-num ${tone ? `tone-${tone}` : ''}`}>{value}</div>
      <div className="lap-tile-note">{note}</div>
    </div>
  );
}

// One series (lap time by lap), so no legend: the title names it. The scale runs from the best lap to a little
// past the slowest clean lap; a lap far off that (lap 1, a pit lap) sits on the top edge as a hollow marker
// with its real time in the tooltip, so one slow lap does not flatten the rest.
function PaceChart({ sum, t, selectedLap, onSelectLap }) {
  const [hover, setHover] = useState(null);
  const [plot, W] = useWidth(720);
  const H = 190, L = 70, R = 14, T = 20, B = 26;
  const { rows, best, clean } = sum;
  const top = Math.max(...clean.map((r) => r.ms), best.ms + 500);
  const span = Math.max(600, (top - best.ms) * 1.15);
  const x = (i) => (rows.length === 1 ? L + (W - L - R) / 2 : L + (i * (W - L - R)) / (rows.length - 1));
  const y = (ms) => H - B - Math.min(1, (ms - best.ms) / span) * (H - T - B);
  const off = (r) => r.ms - best.ms > span;
  const ticks = [0, 0.5, 1].map((k) => best.ms + span * k);
  const path = rows.map((r, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(r.ms).toFixed(1)}`).join(' ');
  const step = rows.length > 1 ? (W - L - R) / (rows.length - 1) : W - L - R;
  const everyN = Math.ceil(rows.length / 14);
  const h = hover != null ? rows[hover] : null;
  return (
    <div className="lap-pace">
      <div className="lap-pace-head">
        <span className="lap-pace-title">{t.pace}</span>
      </div>
      <div className="lap-pace-plot" ref={plot}>
        <svg viewBox={`0 0 ${W} ${H}`} height={H} role="img" aria-label={t.pace} onMouseLeave={() => setHover(null)}>
          {ticks.map((ms, k) => (
            <g key={k}>
              <line x1={L} x2={W - R} y1={y(ms)} y2={y(ms)} className="lap-pace-grid" />
              <text x={L - 8} y={y(ms) + 4} textAnchor="end" className="lap-pace-axis">
                {k === 0 ? msToLapTime(ms) : `+${((ms - best.ms) / 1000).toFixed(1)}`}
              </text>
            </g>
          ))}
          {rows.length > 1 && <path d={path} className="lap-pace-line" />}
          {rows.map((r, i) => {
            const isBest = r === best, isSel = String(selectedLap) === String(r.lap), isOff = off(r);
            return (
              <g key={r.lap}>
                {(i % everyN === 0 || i === rows.length - 1) && (
                  <text x={x(i)} y={H - 8} textAnchor="middle" className="lap-pace-axis">{r.lap}</text>
                )}
                {hover === i && <line x1={x(i)} x2={x(i)} y1={T} y2={H - B} className="lap-pace-cross" />}
                <circle
                  cx={x(i)} cy={y(r.ms)} r={isSel || hover === i ? 6 : 4.5}
                  className={`lap-pace-dot ${isBest ? 'best' : ''} ${isOff ? 'off' : ''} ${isSel ? 'sel' : ''}`}
                />
                {isBest && (
                  <text x={x(i)} y={y(r.ms) - 10} textAnchor={i === 0 ? 'start' : i === rows.length - 1 ? 'end' : 'middle'} className="lap-pace-label">
                    {t.bestTag}
                  </text>
                )}
                {/* hit target: the whole column, far larger than the dot */}
                <rect
                  x={x(i) - step / 2} y={0} width={step} height={H} fill="transparent" style={{ cursor: 'pointer' }}
                  onMouseEnter={() => setHover(i)} onClick={() => onSelectLap && onSelectLap(r.lap)}
                />
              </g>
            );
          })}
        </svg>
        {h && (
          <div className="lap-pace-tip" style={{ left: `${(x(hover) / W) * 100}%` }}>
            <strong>{t.lapN(h.lap)}</strong>
            <span className="mono-num">{msToLapTime(h.ms)}</span>
            <span className="mono-num">
              {h === best ? t.bestTag : off(h) ? t.off(((h.ms - best.ms) / 1000).toFixed(1)) : `+${((h.ms - best.ms) / 1000).toFixed(3)}`}
            </span>
          </div>
        )}
      </div>
      <details className="lap-pace-table">
        <summary>{t.table}</summary>
        <table>
          <tbody>
            {rows.map((r) => (
              <tr key={r.lap}>
                <th scope="row">{t.lapN(r.lap)}</th>
                <td className="mono-num">{msToLapTime(r.ms)}</td>
                <td className="mono-num">{r === best ? t.bestTag : `+${((r.ms - best.ms) / 1000).toFixed(3)}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}

export default function LapSummary({ laps, sectors, language, selectedLap, onSelectLap }) {
  const t = TEXT[language === 'en' ? 'en' : 'ko'];
  const sum = useMemo(() => summariseLaps(laps, sectors), [laps, sectors]);
  if (!sum) return <div className="lap-summary lap-summary-empty">{t.none}</div>;
  const { best, last, clean, avg, sd, theo } = sum;
  const sec = (ms, d = 3) => (ms / 1000).toFixed(d);
  const lastDelta = last.ms - best.ms;
  return (
    <div className="lap-summary">
      <div className="lap-tiles">
        <Tile label={t.best} value={msToLapTime(best.ms)} note={t.lapN(best.lap)} tone="good" />
        <Tile
          label={t.last}
          value={msToLapTime(last.ms)}
          note={`${t.lapN(last.lap)} · ${t.vsBest} ${lastDelta <= 0 ? '±0.000' : `+${sec(lastDelta)}`}`}
        />
        <Tile label={t.avg} value={msToLapTime(avg)} note={t.cleanLaps(clean.length)} />
        <Tile
          label={t.theo}
          value={theo ? msToLapTime(theo) : '-'}
          note={!theo ? t.theoNote : best.ms - theo > 0 ? t.theoGain(sec(best.ms - theo)) : t.theoSame}
        />
        <Tile label={t.cons} value={sd == null ? '-' : `±${sec(sd)}s`} />
      </div>
      <PaceChart sum={sum} t={t} selectedLap={selectedLap} onSelectLap={onSelectLap} />
    </div>
  );
}
