import React from 'react';
import { aboutLaps, plural, word } from './words';
import { numbersOf } from './lapMath';

// Stint forecast: where the tyres and the fuel will be at the flag if the stint goes on as it has. Wear per
// lap comes from the wear recorded at the end of each lap of this stint (falling back to wear / laps on the
// set); the fuel margin is the game's own figure. Order of the wear values everywhere: RL, RR, FL, FR.

const WEAR_LIMIT = 70;   // past this the tyre is on the cliff and punctures become likely

const TEXT = {
  ko: {
    title: '스틴트 예측', wearNow: '현재 마모', perLap: '랩당 마모', atFlag: '체커 때 예상 마모',
    cliff: (x) => `${WEAR_LIMIT}%까지 ${aboutLaps(x, 'ko')}`, cliffNow: `이미 ${WEAR_LIMIT}%를 넘었어요`, noRate: '1랩 후 표시',
    lapsLeft: (n) => `남은 ${n}랩 기준`, fuel: '연료 여유', fuelKg: (kg) => `탱크 ${kg} kg`, laps: '랩', age: (n, c) => `${c} · ${n}랩 사용`,
    ok: '이 페이스면 지금 타이어로 끝까지 갈 수 있어요.', tight: (n) => `끝까지 갈 수는 있지만 체커 때 약 ${n}%로 한계에 가까워요. 후반 타이어 관리가 필요해요.`, pit: (x) => `${x > 0 && x < 1 ? '1랩 안에' : `${aboutLaps(x, 'ko')} 뒤`} ${WEAR_LIMIT}%를 넘어요. 피트 창을 준비하세요.`,
    fuelShort: (x) => `연료가 ${x}랩 모자라요. 리프트 앤 코스트가 필요해요.`, practice: '레이스에서는 체커까지의 예측이 함께 나와요.',
  },
  en: {
    title: 'Stint forecast', wearNow: 'Wear now', perLap: 'Wear per lap', atFlag: 'Wear at the flag',
    cliff: (x) => `${aboutLaps(x, 'en')} to ${WEAR_LIMIT}%`, cliffNow: `already past ${WEAR_LIMIT}%`, noRate: 'after 1 lap',
    lapsLeft: (n) => `over the ${plural(n, 'lap')} left`, fuel: 'Fuel margin', fuelKg: (kg) => `${kg} kg in the tank`, laps: 'laps', age: (n, c) => `${c} · ${plural(n, 'lap')} old`,
    ok: 'At this rate these tyres make it to the end.', tight: (n) => `These tyres make it, but only just: about ${n}% at the flag. Look after them late on.`, pit: (x) => `Past ${WEAR_LIMIT}% in ${aboutLaps(x, 'en')}. Get the pit window ready.`,
    fuelShort: (x) => `${x} laps short on fuel. Lift and coast.`, practice: 'In a race the forecast to the flag is shown as well.',
  },
};

export function wearForecast({ wear, stint, laps, lap, totalLaps, progress = 0.5 }) {
  const worn = numbersOf(wear);
  const left = totalLaps > 0 ? Math.max(0, totalLaps - lap + 1 - progress) : null;
  if (!worn.length) return { now: null, rate: null, left, atFlag: null, toLimit: null };      // the game has not sent the wear
  const now = Math.max(...worn);
  const avg = worn.reduce((x, y) => x + y, 0) / worn.length;
  const age = stint?.tyre_age || 0;
  const done = (laps || []).filter((l) => l.lap < lap);
  // 1) laps of this stint that recorded the wear at their end (live laps): wear only goes up within a stint
  const ends = done.filter((l) => numbersOf(l.tyres_wear).length).map((l) => ({ lap: l.lap, max: Math.max(...numbersOf(l.tyres_wear)) }));
  const run = [];
  for (let i = ends.length - 1; i >= 0; i--) {
    if (run.length && (ends[i].max > run[0].max + 0.01 || ends[i].lap !== run[0].lap - 1)) break;
    run.unshift(ends[i]);
  }
  // 2) laps that only say how much the four tyres wore on average (replayed sessions): the last three laps on
  //    this set, scaled up to the most worn tyre
  const used = done.filter((l) => l.tyre_wear_consumed > 0 && l.lap >= lap - Math.max(1, age)).slice(-3);
  let rate = null;
  if (run.length >= 2) rate = (run[run.length - 1].max - run[0].max) / (run[run.length - 1].lap - run[0].lap);
  else if (used.length) rate = (used.reduce((x, l) => x + l.tyre_wear_consumed, 0) / used.length) * (avg > 0.5 ? now / avg : 1);
  else if (age + progress >= 1 && now > 0) rate = now / (age + progress);      // 3) wear so far over the laps so far
  if (rate != null && !(rate > 0.05)) rate = null;
  return {
    now, rate, left,
    atFlag: rate != null && left != null ? Math.min(100, now + rate * left) : null,
    toLimit: rate != null ? Math.max(0, (WEAR_LIMIT - now) / rate) : null,
  };
}

function Tile({ label, value, unit, note, tone }) {
  return (
    <div className="lap-tile">
      <div className="lap-tile-label">{label}</div>
      <div className={`lap-tile-value mono-num ${tone ? `tone-${tone}` : ''}`}>{value}{unit && <span className="lap-tile-unit">{unit}</span>}</div>
      <div className="lap-tile-note">{note}</div>
    </div>
  );
}

export default function StintForecast({ wear, stint, laps, lap, totalLaps, progress, isRace, language }) {
  const t = TEXT[language === 'en' ? 'en' : 'ko'];
  if (!stint || stint.fuel_laps === undefined) return null;
  const f = wearForecast({ wear, stint, laps, lap, totalLaps: isRace ? totalLaps : 0, progress });
  const fuel = stint.fuel_laps;
  const fuelShort = isRace && fuel < -0.05;
  const pitSoon = isRace && f.toLimit != null && f.left != null && f.toLimit < f.left;
  const tight = isRace && !pitSoon && f.atFlag != null && f.atFlag >= WEAR_LIMIT - 15;
  const verdict = fuelShort ? t.fuelShort(Math.abs(fuel).toFixed(1)) : pitSoon ? t.pit(f.toLimit) : tight ? t.tight(Math.round(f.atFlag)) : isRace && f.rate != null ? t.ok : !isRace ? t.practice : null;
  return (
    <div className="stint-forecast">
      <div className="lap-pace-head">
        <span className="lap-pace-title">{t.title}</span>
        <span className="lap-pace-note">{t.age(stint.tyre_age, word(stint.compound, language))}</span>
      </div>
      <div className="lap-tiles stint-tiles">
        <Tile label={t.wearNow} value={f.now != null ? `${f.now.toFixed(1)}%` : '—'} tone={f.now >= WEAR_LIMIT ? 'bad' : f.now >= 50 ? 'warn' : undefined}
          note={f.now == null ? '' : f.now >= WEAR_LIMIT ? t.cliffNow : f.toLimit != null ? t.cliff(f.toLimit) : t.noRate} />
        <Tile label={t.perLap} value={f.rate != null ? `${f.rate.toFixed(2)}%` : '—'} note={f.rate != null ? '' : t.noRate} />
        {isRace && (
          <Tile label={t.atFlag} value={f.atFlag != null ? `${f.atFlag.toFixed(0)}%` : '—'}
            tone={f.atFlag == null ? undefined : f.atFlag >= WEAR_LIMIT ? 'bad' : f.atFlag >= 55 ? 'warn' : 'good'}
            note={f.left != null ? t.lapsLeft(Math.ceil(f.left)) : ''} />
        )}
        <Tile label={t.fuel} value={`${fuel > 0 ? '+' : fuel < 0 ? '−' : ''}${Math.abs(fuel).toFixed(2)}`} unit={t.laps}
          tone={!isRace ? undefined : fuel < -0.05 ? 'bad' : fuel < 0.2 ? 'warn' : 'good'} note={t.fuelKg(stint.fuel_kg)} />
      </div>
      {verdict && <p className={`stint-verdict ${fuelShort || pitSoon ? 'is-alert' : tight ? 'is-tight' : ''}`}>{verdict}</p>}
    </div>
  );
}
