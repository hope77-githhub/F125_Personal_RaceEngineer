import React from 'react';

// One live chart of the dashboard (speed, pedals): the last few seconds across the full width of its panel, with the
// scale written at its lines. lines: [{ color, values }], marks: the values that get a line, unit: after the top one.
// The drawing is stretched to the panel; the text is HTML over it, so it is not.
export default function LiveTrace({ title, now, lines, max, marks, unit = '', height }) {
  const top = (v) => 100 - (Math.min(max, Math.max(0, v)) / max) * 100;
  return (
    <div className="live-box live-trace">
      <div className="live-trace-head">
        <span className="live-trace-title">{title}</span>
        <span className="live-trace-now">{now}</span>
      </div>
      <div className="live-trace-plot" style={{ height }}>
        {marks.map((v, i) => (
          <span key={v} className="live-trace-mark mono-num" style={{ top: `${top(v)}%` }}>
            {v}{i === marks.length - 1 ? unit : ''}
          </span>
        ))}
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          {marks.map((v) => <line key={v} x1="0" x2="100" y1={top(v)} y2={top(v)} className="live-trace-grid" />)}
          {lines.map((line) => (
            <path
              key={line.color}
              d={line.values.map((v, i) => `${i ? 'L' : 'M'}${((i / Math.max(1, line.values.length - 1)) * 100).toFixed(2)} ${top(v).toFixed(2)}`).join(' ')}
              stroke={line.color}
              className="live-trace-line"
            />
          ))}
        </svg>
      </div>
    </div>
  );
}
