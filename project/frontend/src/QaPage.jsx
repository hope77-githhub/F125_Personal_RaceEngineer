import React, { useEffect, useState } from 'react';
import RadioCatalog from './RadioCatalog';
import { Segmented } from './ui';

// QA tab (main screen): what the TV overlay can show and which game data it is getting.
//  - source "live": the real overlay fed by F1 25 (port 8090)
//  - source "demo": a simulated race / qualifying on its own overlay server (port 8095), no game needed
// Backend: GET /api/qa/overlay, POST /api/qa/overlay/demo, POST /api/qa/overlay/ui (backend/main.py).

// the backend that served this page (normally :8080); the Vite dev server (:5173) talks to :8080
const API =
  typeof window !== 'undefined' && window.location.protocol.startsWith('http') && window.location.port !== '5173'
    ? window.location.origin
    : 'http://localhost:8080';

const PACKETS = {
  0: 'Motion',
  1: 'Session',
  2: 'Lap Data',
  3: 'Event',
  4: 'Participants',
  5: 'Car Setups',
  6: 'Car Telemetry',
  7: 'Car Status',
  8: 'Final Classification',
  9: 'Lobby Info',
  10: 'Car Damage',
  11: 'Session History',
  12: 'Tyre Sets',
  13: 'Motion Ex',
  14: 'Time Trial',
  15: 'Lap Positions',
  16: 'Car Telemetry 2 (2026)',
};

// every overlay element, what it shows and the packets it needs (opt = only some seasons / situations)
const ELEMENTS = [
  { key: 'tower', needs: [2, 4, 7, 1], opt: [11],
    ko: ['순위표', '순위, 간격, 타이어, 피트 상태, SC·레드 플래그 배너'],
    en: ['Tower', 'Position, gap, tyre, pit status, SC / red flag banner'] },
  { key: 'cards', needs: [2, 4, 1], opt: [11],
    ko: ['퀄리 랩 카드', '달리는 차의 섹터 진행과 랩 기록 (최대 3장)'],
    en: ['Qualifying cards', 'Sector progress and lap time of cars on a lap (up to 3)'] },
  { key: 'lap', needs: [2], opt: [11],
    ko: ['내 랩 카드', '내 현재 랩 타임과 섹터'],
    en: ['My lap card', 'My current lap time and sectors'] },
  { key: 'halo', needs: [6, 7, 2], opt: [16],
    ko: ['헤일로 HUD', '속도, 기어, RPM, 페달, DRS·에어로, ERS, 코너 번호'],
    en: ['Halo HUD', 'Speed, gear, RPM, pedals, DRS / aero, ERS, turn number'] },
  { key: 'flags', needs: [1, 3, 2], opt: [],
    ko: ['SC / VSC', 'SC·VSC·레드 플래그, 노란 깃발, SC 델타'],
    en: ['SC / VSC', 'Safety car, VSC, red flag, yellow flags, SC delta'] },
  { key: 'fastest', needs: [3, 4], opt: [],
    ko: ['패스티스트 랩', '패스티스트 랩 드라이버와 기록'],
    en: ['Fastest lap', 'Who set the fastest lap and the time'] },
  { key: 'onboard', needs: [4, 1], opt: [],
    ko: ['온보드 카드', '보고 있는 차의 드라이버·팀·번호'],
    en: ['Onboard card', 'Driver, team and number of the viewed car'] },
  { key: 'radio', needs: [4], opt: [],
    ko: ['팀 라디오 카드', '무전이 나오는 동안 내 이름·팀·번호와 무전 내용'],
    en: ['Team radio card', 'While the engineer talks: my name, team, number and the words'] },
  { key: 'car', needs: [10, 7], opt: [],
    ko: ['차량 상태 카드', '바퀴별 타이어 마모, 남는 연료(레이스), 차체 손상'],
    en: ['Car status card', 'Tyre wear per wheel, fuel in hand (race), bodywork damage'] },
  { key: 'compact', needs: [2, 4], opt: [],
    ko: ['컴팩트 타워', '선두와 내 앞뒤 2대씩만 표시 (Ctrl+Alt+R)'],
    en: ['Compact tower', 'Leader and two cars either side of me only (Ctrl+Alt+R)'] },
];

const T = {
  ko: {
    title: 'QA 테스트',
    all: '전체',
    auto: '자동',
    diag: '진단',
    live: '게임',
    demo: '데모',
    raceDemo: '레이스',
    qualiDemo: '퀄리',
    stopDemo: '끄기',
    liveOff: (on) => (on ? '게임 대기 중' : 'TV 오버레이가 꺼져 있어요'),
    demoOff: '레이스나 퀄리 데모를 켜세요',
    gameAge: (s) => (s == null ? '게임 데이터 없음' : s < 5 ? '● 수신 중' : `${s}초 전 수신`),
    layout: '레이아웃',
    colEl: '요소',
    colShows: '표시 내용',
    colNeeds: '필요한 데이터',
    colStatus: '상태',
    st: { ok: '수신 중', part: '일부만', none: '없음', demo: '데모 데이터', off: '-' },
    session: '세션',
    sessionType: '세션 종류',
    laps: '총 랩',
    timeLeft: '남은 시간',
    sc: '세이프티카',
    red: '레드 플래그',
    yellow: '노란 깃발 구역',
    paused: '일시정지',
    car: '보는 차 (헤일로)',
    speed: '속도',
    gear: '기어',
    rpm: 'RPM',
    thr: '스로틀 / 브레이크',
    drs: 'DRS',
    ers: 'ERS',
    turn: '코너',
    standings: '순위 (상위 8)',
    packets: '받은 패킷',
    colId: 'ID',
    colName: '종류',
    colCount: '수신 수',
    colLayout: '형식 확인',
    noPackets: '받은 패킷이 없어요.',
    yes: '예',
    no: '아니오',
    scNames: ['없음', 'SC', 'VSC', '포메이션 랩'],
    backendDown: '백엔드(8080)에 연결되지 않았어요.',
  },
  en: {
    title: 'QA test',
    all: 'All',
    auto: 'Auto',
    diag: 'Diagnostics',
    live: 'Game',
    demo: 'Demo',
    raceDemo: 'Race',
    qualiDemo: 'Quali',
    stopDemo: 'Off',
    liveOff: (on) => (on ? 'Waiting for the game' : 'The TV overlay is off'),
    demoOff: 'Turn on the race or quali demo',
    gameAge: (s) => (s == null ? 'No game data' : s < 5 ? '● Receiving' : `Last data ${s}s ago`),
    layout: 'Layout',
    colEl: 'Element',
    colShows: 'Shows',
    colNeeds: 'Needs',
    colStatus: 'Status',
    st: { ok: 'Receiving', part: 'Partly', none: 'None', demo: 'Demo data', off: '-' },
    session: 'Session',
    sessionType: 'Session type',
    laps: 'Total laps',
    timeLeft: 'Time left',
    sc: 'Safety car',
    red: 'Red flag',
    yellow: 'Yellow sectors',
    paused: 'Paused',
    car: 'Viewed car (halo)',
    speed: 'Speed',
    gear: 'Gear',
    rpm: 'RPM',
    thr: 'Throttle / brake',
    drs: 'DRS',
    ers: 'ERS',
    turn: 'Turn',
    standings: 'Standings (top 8)',
    packets: 'Packets received',
    colId: 'ID',
    colName: 'Type',
    colCount: 'Count',
    colLayout: 'Layout OK',
    noPackets: 'No packets received.',
    yes: 'Yes',
    no: 'No',
    scNames: ['None', 'SC', 'VSC', 'Formation lap'],
    backendDown: 'No connection to the backend (8080).',
  },
};

const sessionName = (t, lang) => {
  const ko = lang === 'ko';
  if (t >= 1 && t <= 4) return ko ? `프랙티스 (${t})` : `Practice (${t})`;
  if (t >= 5 && t <= 14) return ko ? `퀄리파잉 (${t})` : `Qualifying (${t})`;
  if (t >= 15 && t <= 17) return ko ? `레이스 (${t})` : `Race (${t})`;
  if (t === 18) return ko ? '타임 트라이얼' : 'Time trial';
  return t ? String(t) : '-';
};
const fmtLap = (ms) => (ms > 0 ? `${Math.floor(ms / 60000)}:${((ms % 60000) / 1000).toFixed(3).padStart(6, '0')}` : '-');
const TYRES = { 16: 'S', 17: 'M', 18: 'H', 7: 'I', 8: 'W' };

const box = {
  padding: '14px 16px',
  borderRadius: 'var(--rounded-lg)',
  background: 'var(--color-surface-soft)',
  border: '1px solid var(--color-hairline)',
};
const small = { fontSize: '12px', fontWeight: 600, color: 'var(--color-muted)', marginBottom: '6px' };
const cell = { padding: '7px 8px', borderTop: '1px solid var(--color-hairline)', verticalAlign: 'top', fontSize: '13px' };
const head = { ...cell, borderTop: 'none', textAlign: 'left', fontSize: '11px', fontWeight: 600, color: 'var(--color-muted)' };
const STATUS_COLOR = { ok: 'var(--color-semantic-up)', part: '#b7791f', none: 'var(--color-semantic-down)', demo: 'var(--color-primary)', off: 'var(--color-muted)' };

function Row({ label, value }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', fontSize: '13px', padding: '2px 0' }}>
      <span style={{ color: 'var(--color-body)' }}>{label}</span>
      <span className="mono-num" style={{ color: 'var(--color-ink)', fontWeight: 600 }}>{value}</span>
    </div>
  );
}

export default function QaPage({ language = 'ko' }) {
  const t = T[language] || T.en;
  const [source, setSource] = useState('demo');
  const [snap, setSnap] = useState(null);
  const [offline, setOffline] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [frameKey, setFrameKey] = useState(0);

  useEffect(() => {
    let stop = false;
    let timer = null;
    const poll = async () => {
      try {
        const res = await fetch(`${API}/api/qa/overlay?source=${source}`);
        const data = await res.json();
        if (!stop) {
          setSnap(data);
          setOffline(false);
        }
      } catch (e) {
        if (!stop) setOffline(true);
      }
      if (!stop) timer = setTimeout(poll, 1000);
    };
    poll();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [source]);

  const post = async (path, body) => {
    const res = await fetch(`${API}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    return res.json();
  };

  const startDemo = async (mode) => {
    setBusy(true);
    setError('');
    try {
      const d = await post('/api/qa/overlay/demo', { mode });
      if (d.error) setError(d.error);
      setSource('demo');
      setFrameKey((k) => k + 1);
    } catch (e) {
      setOffline(true);
    } finally {
      setBusy(false);
    }
  };

  const ui = (body) => post('/api/qa/overlay/ui', { source, ...body }).catch(() => setOffline(true));

  const running = snap && snap.running;
  const st = (snap && snap.state) || {};
  const uiState = st.ui || {};
  const packets = (snap && snap.packets) || {};
  const isDemo = source === 'demo';
  const statusOf = (el) => {
    if (!running) return 'off';
    if (isDemo) return 'demo';
    const have = el.needs.filter((id) => (packets[id] || {}).count > 0).length;
    return have === el.needs.length ? 'ok' : have ? 'part' : 'none';
  };
  const car = st.car || {};
  const viewed = (st.cars || []).find((c) => c.idx === st.viewCar);
  const ersPct = st.ers ? Math.round(Math.max(0, Math.min(1, st.ers.store / 4000000)) * 100) : null;

  const demoMode = snap && snap.demo && snap.demo.running ? snap.demo.mode : 'off';
  const pick = (src) => { setSource(src); setFrameKey((k) => k + 1); };
  const idle = isDemo ? t.demoOff : t.liveOff(snap && snap.enabled);

  return (
    <div className="qa">
      <div className="qa-head">
        <h1 className="setup-title" style={{ margin: 0 }}>{t.title}</h1>
        <div className="qa-controls">
          <Segmented label={t.title} value={source} onChange={pick} options={[['demo', t.demo], ['live', t.live]]} />
          {isDemo ? (
            <Segmented
              label={t.demo}
              value={demoMode}
              onChange={(m) => !busy && startDemo(m)}
              options={[['race', t.raceDemo], ['quali', t.qualiDemo], ['off', t.stopDemo]]}
            />
          ) : (
            running && <span className="qa-status">{t.gameAge(snap.live_game_age_s)}</span>
          )}
        </div>
      </div>
      {offline && <div className="qa-alert">{t.backendDown}</div>}
      {error && <div className="qa-alert">{error}</div>}

      {/* preview + HUD switches */}
      <div className="card" style={{ marginBottom: '20px' }}>
        <div style={{ position: 'relative', width: '100%', aspectRatio: '16 / 9', background: '#1d2026', borderRadius: 'var(--rounded-md)', overflow: 'hidden' }}>
          {running ? (
            <iframe key={`${source}-${frameKey}`} title="overlay" src={snap.url} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', border: 0 }} />
          ) : (
            <div style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#9aa1ad', fontSize: '14px', padding: '20px', textAlign: 'center' }}>
              {idle}
            </div>
          )}
        </div>
        {running && (
          <div className="qa-toggles">
            {['all', ...ELEMENTS.map((e) => e.key)].map((k) => {
              const el = ELEMENTS.find((e) => e.key === k);
              const on = !!uiState[k];
              return (
                <button key={k} type="button" aria-pressed={on} title={el ? (el[language] || el.en)[1] : undefined}
                  className={`btn-secondary-light qa-chip ${on ? 'active' : ''}`} onClick={() => ui({ key: k, value: !on })}>
                  {k === 'all' ? t.all : (el[language] || el.en)[0]}
                </button>
              );
            })}
            <span style={{ flex: 1 }} />
            <span className="qa-status" style={{ fontSize: '12px' }}>{t.layout}</span>
            <Segmented
              label={t.layout}
              value={uiState.mode}
              onChange={(m) => ui({ mode: m })}
              options={[['auto', t.auto], ['quali', t.qualiDemo], ['race', t.raceDemo]]}
            />
          </div>
        )}
      </div>

      {/* diagnostics: which game data each element gets, and the values the overlay holds */}
      <details className="card qa-details">
        <summary>{t.diag}</summary>
        <div style={{ overflowX: 'auto', marginTop: '12px' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', color: 'var(--color-ink)' }}>
            <thead>
              <tr><th style={head}>{t.colEl}</th><th style={head}>{t.colShows}</th><th style={head}>{t.colNeeds}</th><th style={head}>{t.colStatus}</th></tr>
            </thead>
            <tbody>
              {ELEMENTS.map((el) => {
                const [name, shows] = el[language] || el.en;
                const s = statusOf(el);
                return (
                  <tr key={el.key}>
                    <td style={{ ...cell, fontWeight: 600, whiteSpace: 'nowrap' }}>{name}</td>
                    <td style={cell}>{shows}</td>
                    <td style={{ ...cell, fontSize: '12px' }}>
                      {el.needs.map((id) => PACKETS[id]).join(', ')}
                      {el.opt.length > 0 && (
                        <span style={{ color: 'var(--color-muted)' }}> + {el.opt.map((id) => PACKETS[id]).join(', ')}</span>
                      )}
                    </td>
                    <td style={{ ...cell, fontWeight: 700, color: STATUS_COLOR[s], whiteSpace: 'nowrap' }}>{t.st[s]}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {running && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '12px', marginTop: '16px' }}>
              <div style={box}>
                <div style={small}>{t.session}</div>
                <Row label={t.sessionType} value={sessionName(st.sessionType, language)} />
                <Row label={t.laps} value={st.totalLaps || '-'} />
                <Row label={t.timeLeft} value={st.sessionTimeLeft ? `${Math.floor(st.sessionTimeLeft / 60)}:${String(st.sessionTimeLeft % 60).padStart(2, '0')}` : '-'} />
                <Row label={t.sc} value={t.scNames[st.safetyCar] || st.safetyCar || '-'} />
                <Row label="SC delta" value={st.safetyDelta && st.safetyDelta.seconds != null ? `${st.safetyDelta.seconds.toFixed(2)}s` : '-'} />
                <Row label={t.red} value={st.redFlag ? t.yes : t.no} />
                <Row label={t.yellow} value={st.yellowZones ?? '-'} />
                <Row label={t.paused} value={st.gamePaused ? t.yes : t.no} />
              </div>
              <div style={box}>
                <div style={small}>{t.car}{viewed ? ` · ${viewed.name || viewed.code}` : ''}</div>
                <Row label={t.speed} value={car.speed != null ? `${car.speed} km/h` : '-'} />
                <Row label={t.gear} value={car.gear === 0 ? 'N' : car.gear === -1 ? 'R' : car.gear ?? '-'} />
                <Row label={t.rpm} value={car.rpm ?? '-'} />
                <Row label={t.thr} value={car.throttle != null ? `${Math.round(car.throttle * 100)}% / ${Math.round((car.brake || 0) * 100)}%` : '-'} />
                <Row label={t.drs} value={car.drs ? t.yes : t.no} />
                <Row label={t.ers} value={ersPct != null ? `${ersPct}%` : '-'} />
                <Row label={t.turn} value={st.turn && st.turn.n ? `T${st.turn.n}${st.turn.total ? ` / ${st.turn.total}` : ''}` : (st.turn && st.turn.status) || '-'} />
              </div>
              <div style={box}>
                <div style={small}>{t.standings}</div>
                {(st.cars || []).slice(0, 8).map((c) => (
                  <div key={c.idx} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', padding: '1px 0', fontWeight: c.idx === st.player ? 700 : 400 }}>
                    <span>P{c.pos} {c.name || c.code}</span>
                    <span className="mono-num">{TYRES[c.tyre] || '-'} · {c.bestLap ? fmtLap(c.bestLap) : c.lastLap ? fmtLap(c.lastLap) : '-'}</span>
                  </div>
                ))}
              </div>
            </div>
            {!isDemo && (
              <div style={{ marginTop: '16px' }}>
                <div style={small}>{t.packets}</div>
                {Object.keys(packets).length ? (
                  <table style={{ width: '100%', borderCollapse: 'collapse', color: 'var(--color-ink)' }}>
                    <thead>
                      <tr><th style={head}>{t.colId}</th><th style={head}>{t.colName}</th><th style={head}>{t.colCount}</th><th style={head}>{t.colLayout}</th></tr>
                    </thead>
                    <tbody>
                      {Object.entries(packets).sort((a, b) => Number(a[0]) - Number(b[0])).map(([id, p]) => (
                        <tr key={id}>
                          <td style={cell}>{id}</td>
                          <td style={cell}>{PACKETS[id] || '-'}</td>
                          <td style={cell} className="mono-num">{p.count}</td>
                          <td style={cell}>{p.parsed === undefined || p.parsed === null ? '-' : p.parsed === false ? t.no : t.yes}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <div style={{ fontSize: '13px', color: 'var(--color-muted)' }}>{t.noPackets}</div>
                )}
              </div>
            )}
          </>
        )}
      </details>

      {/* what the engineer says and when (backend/radio) */}
      <RadioCatalog language={language} />
    </div>
  );
}
