import React, { useId, useState } from 'react';

// Small controls shared by the setup screen and the QA page. Styles: design-system.css (.switch, .seg, .help).

export function Switch({ on, onChange, label, disabled }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={!!on}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!on)}
      className={`switch ${on ? 'is-on' : ''}`}
    >
      <span className="switch-knob" />
    </button>
  );
}

export function Segmented({ value, onChange, options, label }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([v, text]) => (
        <button
          key={String(v)}
          type="button"
          aria-pressed={value === v}
          className={value === v ? 'is-on' : ''}
          onClick={() => onChange(v)}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

// "?" next to a label: the one detail a player may need, shown on hover or focus; Esc puts it away.
// label: what a screen reader calls the button; the detail is read after it.
export function Help({ text, label }) {
  const id = useId();
  const [shut, setShut] = useState(false);
  return (
    <button
      type="button"
      className={`help ${shut ? 'is-shut' : ''}`}
      aria-label={label}
      aria-describedby={id}
      onKeyDown={(e) => { if (e.key === 'Escape') setShut(true); }}
      onBlur={() => setShut(false)}
      onMouseLeave={() => setShut(false)}
    >
      ?
      <span className="help-pop" role="tooltip" id={id}>{text}</span>
    </button>
  );
}
