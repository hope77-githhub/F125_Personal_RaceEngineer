import React, { useMemo } from 'react';
import { bestLapOf, completeLaps, fmtDelta, isValidLap, lapTimeline, liveDelta, sectorsOf } from './lapMath';
import { msToLapTime } from './LapSummary';

// Live delta: how far the lap in progress is ahead of or behind the driver's best lap at this point of the
// track, and the lap time it is heading for. The game does not send this; it is worked out from the lap clock
// of the two laps at the same distance (lapMath.js). The one number a driver glances at on a push lap.

const TEXT = {
  ko: {
    title: '베스트 랩 대비', ref: (lap, time) => `기준: ${lap}랩 ${time}`, faster: '빠름', slower: '느림', level: '동일',
    predicted: '예상 랩 타임', waitRef: '완주한 랩이 생기면 그 랩과 비교한 실시간 델타가 나와요.',
    waitLap: '이번 랩이 시작되면 델타가 표시돼요.', last: (n) => `지난 랩 (${n}랩)`, newBest: '새 베스트 랩!', vsBest: '베스트 대비', invalid: '무효', estimate: '추정 ±0.2초', scale: '초',
  },
  en: {
    title: 'Against your best lap', ref: (lap, time) => `Reference: lap ${lap}, ${time}`, faster: 'faster', slower: 'slower', level: 'level',
    predicted: 'Predicted lap', waitRef: 'Finish a lap and the live delta against it appears here.',
    waitLap: 'The delta appears once this lap is under way.', last: (n) => `Last lap (lap ${n})`, newBest: 'New best lap!', vsBest: 'to your best', invalid: 'Invalid', estimate: 'estimated ±0.2 s', scale: 's',
  },
};
const RANGE_MS = 1500;   // the bar runs from -1.5 s to +1.5 s; beyond that it stays full

export default function LiveDelta({ points, laps, sectors, lap, trackLength, sectorStarts, language }) {
  const t = TEXT[language === 'en' ? 'en' : 'ko'];
  const best = useMemo(() => bestLapOf(laps, trackLength, sectors), [laps, trackLength, sectors]);
  const s2 = sectorStarts?.s2, s3 = sectorStarts?.s3;
  const ref = useMemo(() => (best ? lapTimeline(best.telemetry_points, best.time_ms, trackLength, { sectors: sectorsOf(best, { s2, s3 }) }) : null), [best, trackLength, s2, s3]);
  const live = useMemo(() => liveDelta(points, ref, best ? best.time_ms : 0), [points, ref, best]);

  // the lap just finished: the result a driver looks for as they cross the line
  const last = useMemo(() => {
    const done = completeLaps(laps, trackLength, sectors).filter((l) => l.time_ms > 0 && (!(lap > 0) || l.lap < lap));
    return done.length ? done[done.length - 1] : null;
  }, [laps, lap, trackLength, sectors]);

  if (!best) return <div className="live-delta is-empty">{t.waitRef}</div>;
  const lastIsBest = last && last.lap === best.lap;
  const bestCounts = isValidLap(best, sectors);      // false while the reference is a lap the game deleted: there is no valid one yet
  const ms = live ? live.ms : 0;
  const tone = !live ? 'idle' : ms < -5 ? 'good' : ms > 5 ? 'bad' : 'idle';
  const width = live ? Math.min(1, Math.abs(ms) / RANGE_MS) * 50 : 0;
  return (
    <div className={`live-delta tone-${tone}`}>
      <div className="live-delta-main">
        <div className="live-delta-label">{t.title}</div>
        <div className="live-delta-value mono-num">
          {live ? fmtDelta(ms) : '—'}
          {live && <span className="live-delta-word">{tone === 'good' ? t.faster : tone === 'bad' ? t.slower : t.level}</span>}
        </div>
        <div className="live-delta-ref">{t.ref(best.lap, msToLapTime(best.time_ms))}{ref && !ref.exact ? ` · ${t.estimate}` : ''}</div>
      </div>
      <div className="live-delta-bar-wrap">
        <div className="live-delta-bar" role="img" aria-label={live ? `${fmtDelta(ms)} ${t.scale}` : t.waitLap}>
          {/* faster grows to the left of the centre line, slower to the right */}
          <span className="live-delta-fill" style={tone === 'good' ? { right: '50%', width: `${width}%` } : { left: '50%', width: `${width}%` }} />
          <span className="live-delta-zero" />
        </div>
        <div className="live-delta-scale mono-num">
          <span>−{RANGE_MS / 1000}</span><span>0</span><span>+{RANGE_MS / 1000}</span>
        </div>
        {!live && <div className="live-delta-ref">{t.waitLap}</div>}
      </div>
      <div className="live-delta-side">
        <div className="live-delta-label">{t.predicted}</div>
        <div className="live-delta-pred mono-num">{live && live.predicted ? msToLapTime(Math.round(live.predicted)) : '—'}</div>
        <div className="live-delta-progress" aria-hidden="true"><span style={{ width: `${live ? Math.round(live.progress * 100) : 0}%` }} /></div>
      </div>
      {last && (
        <div key={last.lap} className={`live-delta-last ${lastIsBest && bestCounts ? 'is-best' : ''}`}>
          <span className="live-delta-label">{t.last(last.lap)}</span>
          <span className="live-delta-last-time mono-num">{msToLapTime(last.time_ms)}</span>
          {lastIsBest
            ? bestCounts ? <span className="live-delta-last-tag">{t.newBest}</span> : <span className="tag-muted">{t.invalid}</span>
            : <span className="live-delta-last-diff">{t.vsBest} <span className="mono-num">{fmtDelta(last.time_ms - best.time_ms)}</span></span>}
        </div>
      )}
    </div>
  );
}
