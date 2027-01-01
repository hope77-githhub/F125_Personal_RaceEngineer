import React, { useEffect, useRef } from 'react';
import { driverName, gapText, plural, word } from './words';

// The standings beside the live numbers. All 22 cars do not fit, so the list keeps the driver's own row in the middle:
// it moves when the position changes, and stays where it is while the pointer is on the list or the keyboard is in it.

const TYRE = { Soft: '#ff5a5f', Medium: '#ffd24a', Hard: '#f2f3f5', Inter: '#3fcf7f', Wet: '#4f9dff' };   // as on TV

export default function Standings({ players, selectedId, onSelect, language }) {
  const list = useRef(null);
  const own = useRef(null);
  const reading = useRef(false);
  const ko = language !== 'en';
  const position = players.find((p) => p.name?.includes('(You)'))?.position;

  useEffect(() => {
    const box = list.current;
    const show = () => {
      const row = own.current;
      if (row && !reading.current) box.scrollTop = row.offsetTop - (box.clientHeight - row.offsetHeight) / 2;
    };
    const sizes = new ResizeObserver(show);      // the list gets its height from the panel beside it, after the first draw
    sizes.observe(box);
    show();
    return () => sizes.disconnect();
  }, [position, players.length]);

  return (
    <div className="product-ui-card-dark standings">
      <div className="card-header">
        <h2 className="card-title">{ko ? '순위' : 'Standings'}</h2>
        <span className="standings-count">{ko ? `${players.length}대` : plural(players.length, 'car')}</span>
      </div>
      <div
        className="standings-list"
        ref={list}
        onPointerEnter={() => { reading.current = true; }}
        onPointerLeave={() => { reading.current = false; }}
        onFocus={() => { reading.current = true; }}
        onBlur={() => { reading.current = false; }}
      >
        {players.map((p) => {
          const you = p.name?.includes('(You)');
          return (
            <button
              key={p.id}
              type="button"
              ref={you ? own : null}
              aria-pressed={p.id === selectedId}
              className={`standings-row ${p.id === selectedId ? 'is-on' : ''} ${you ? 'is-you' : ''}`}
              onClick={() => onSelect(p)}
            >
              <span className="standings-pos mono-num">{p.position}</span>
              <span className="standings-name">{driverName(p.name, language)}</span>
              <span className="standings-tyre" title={word(p.tyre_compound, language)}>
                <i role="img" aria-label={word(p.tyre_compound, language)} style={{ borderColor: TYRE[p.tyre_compound] || 'transparent' }} />
                {ko ? `${p.current_lap}랩` : `Lap ${p.current_lap}`}
              </span>
              <span className="standings-gap mono-num">{gapText(p.gap, language)}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
