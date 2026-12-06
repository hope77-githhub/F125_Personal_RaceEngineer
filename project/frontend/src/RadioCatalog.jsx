import React, { useEffect, useRef, useState } from 'react';

// Engineer radio catalogue (QA page): every situation the engineer calls, by topic, with its trigger, an example
// call and a play button. The data comes from backend/radio through /api/radio/catalog, so the list is always
// what the app can actually say.

const API =
  window.location.port === '5173' || window.location.port === '5174'
    ? 'http://localhost:8080'
    : `${window.location.protocol}//${window.location.host}`;

const T = {
  ko: {
    title: '엔지니어 무전 상황',
    intro: '엔지니어가 어떤 상황에서 무슨 말을 하는지 주제별로 보고 예시를 들어 볼 수 있어요. LIVE 대시보드가 열려 있으면 "대시보드로 보내기"로 실제 무전처럼(차임·무전 필터·TV 오버레이 카드) 재생돼요.',
    summary: (s, l, m) => `상황 ${s}개 · 문구 ${l}개` + (m ? ` · 음성 파일이 아직 없는 문구 ${m}개` : ' · 모든 문구에 음성 파일 있음'),
    all: '전체',
    when: '나오는 조건',
    play: '듣기',
    stop: '정지',
    send: '대시보드로 보내기',
    noAudio: '음성 없음 (자막만)',
    sessions: { practice: '프랙티스', qualifying: '퀄리파잉', race: '레이스' },
    priority: (p) => (p >= 100 ? '최우선' : p >= 85 ? '긴급' : p >= 70 ? '중요' : p >= 50 ? '보통' : '분위기'),
    offline: '백엔드(8080)에 연결되지 않았어요.',
    sent: '보냈어요',
  },
  en: {
    title: 'Engineer radio situations',
    intro: 'What the engineer says and when, by topic, with an example of each call. With a LIVE dashboard open, "Send to dashboard" plays it like a real call (chime, radio filter, TV overlay card).',
    summary: (s, l, m) => `${s} situations · ${l} lines` + (m ? ` · ${m} lines without a voice file yet` : ' · every line has a voice file'),
    all: 'All',
    when: 'When',
    play: 'Play',
    stop: 'Stop',
    send: 'Send to dashboard',
    noAudio: 'No audio (text only)',
    sessions: { practice: 'Practice', qualifying: 'Qualifying', race: 'Race' },
    priority: (p) => (p >= 100 ? 'Critical' : p >= 85 ? 'Urgent' : p >= 70 ? 'Important' : p >= 50 ? 'Normal' : 'Colour'),
    offline: 'No connection to the backend (8080).',
    sent: 'Sent',
  },
};

const chip = { fontSize: '11px', fontWeight: 600, padding: '2px 8px', borderRadius: '999px', border: '1px solid var(--color-hairline)', color: 'var(--color-body)', whiteSpace: 'nowrap' };
const smallBtn = { fontSize: '12px', padding: '4px 10px', height: 'auto' };
const PRIORITY_COLOR = (p) => (p >= 100 ? 'var(--color-semantic-down)' : p >= 85 ? '#b7791f' : p >= 70 ? 'var(--color-primary)' : 'var(--color-muted)');

export default function RadioCatalog({ language = 'ko' }) {
  const t = T[language] || T.en;
  const ko = language === 'ko';
  const [data, setData] = useState(null);
  const [offline, setOffline] = useState(false);
  const [topic, setTopic] = useState('all');
  const [playing, setPlaying] = useState(null);
  const [sent, setSent] = useState(null);
  const audioRef = useRef(null);
  const tokenRef = useRef(0);

  useEffect(() => {
    let alive = true;
    fetch(`${API}/api/radio/catalog`)
      .then((r) => r.json())
      .then((d) => { if (alive) setData(d); })
      .catch(() => { if (alive) setOffline(true); });
    return () => {
      alive = false;
      tokenRef.current += 1;
      if (audioRef.current) audioRef.current.pause();
    };
  }, []);

  const stop = () => {
    tokenRef.current += 1;
    if (audioRef.current) audioRef.current.pause();
    audioRef.current = null;
    setPlaying(null);
  };

  // The lines of a call back to back, as plain audio (the dashboard adds the chime and the radio filter).
  const play = (sit) => {
    stop();
    const token = tokenRef.current;
    const urls = [...sit.sample.urls];
    setPlaying(sit.id);
    const next = () => {
      if (token !== tokenRef.current) return;
      const url = urls.shift();
      if (!url) { setPlaying(null); return; }
      const audio = new Audio(`${API}${url}`);
      audioRef.current = audio;
      audio.onended = next;
      audio.onerror = next;
      audio.play().catch(next);
    };
    next();
  };

  const send = async (sit) => {
    try {
      await fetch(`${API}/api/radio/test/${sit.id}`, { method: 'POST' });
      setSent(sit.id);
      setTimeout(() => setSent((id) => (id === sit.id ? null : id)), 2000);
    } catch (e) {
      setOffline(true);
    }
  };

  if (offline) {
    return <div className="card" style={{ marginTop: '20px', color: 'var(--color-semantic-down)' }}>{t.offline}</div>;
  }
  if (!data) return null;
  const topics = data.topics.filter((tp) => topic === 'all' || tp.topic === topic);
  const count = data.topics.reduce((n, tp) => n + tp.situations.length, 0);

  return (
    <div className="card" style={{ marginTop: '20px' }}>
      <h2 className="card-header" style={{ fontSize: '18px', marginBottom: '6px' }}>{t.title}</h2>
      <p style={{ color: 'var(--color-body)', fontSize: '13px', margin: '0 0 6px' }}>{t.intro}</p>
      <div style={{ fontSize: '12px', fontWeight: 600, color: data.missing ? '#b7791f' : 'var(--color-muted)', marginBottom: '12px' }}>
        {t.summary(count, data.lines, data.missing)}
      </div>
      <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginBottom: '14px' }}>
        <button type="button" className={`btn-secondary-light ${topic === 'all' ? 'active' : ''}`} style={smallBtn} onClick={() => setTopic('all')}>{t.all}</button>
        {data.topics.map((tp) => (
          <button key={tp.topic} type="button" className={`btn-secondary-light ${topic === tp.topic ? 'active' : ''}`} style={smallBtn} onClick={() => setTopic(tp.topic)}>
            {ko ? tp.title : tp.topic} ({tp.situations.length})
          </button>
        ))}
      </div>
      {topics.map((tp) => (
        <div key={tp.topic} style={{ marginBottom: '18px' }}>
          <div style={{ fontSize: '13px', fontWeight: 700, color: 'var(--color-ink)', margin: '0 0 6px' }}>
            {ko ? tp.title : tp.topic}
            <span style={{ fontWeight: 400, color: 'var(--color-muted)', marginLeft: '8px', fontSize: '12px' }}>
              backend/radio/lines/{tp.topic}.py · {tp.lines}{tp.missing ? ` (−${tp.missing})` : ''}
            </span>
          </div>
          {tp.situations.map((sit) => (
            <div key={sit.id} style={{ padding: '10px 0', borderTop: '1px solid var(--color-hairline)' }}>
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                <span style={{ fontSize: '14px', fontWeight: 600, color: 'var(--color-ink)' }}>{ko ? sit.ko : sit.title}</span>
                <span style={{ ...chip, color: PRIORITY_COLOR(sit.priority), borderColor: PRIORITY_COLOR(sit.priority) }}>{t.priority(sit.priority)}</span>
                <span style={chip}>{sit.badge}</span>
                {sit.sessions.map((s) => <span key={s} style={chip}>{t.sessions[s] || s}</span>)}
                <span style={{ flex: 1 }} />
                {sit.sample.baked ? (
                  <button type="button" className={`btn-secondary-light ${playing === sit.id ? 'active' : ''}`} style={smallBtn}
                    onClick={() => (playing === sit.id ? stop() : play(sit))}>
                    {playing === sit.id ? `■ ${t.stop}` : `▶ ${t.play}`}
                  </button>
                ) : (
                  <span style={{ ...chip, color: '#b7791f', borderColor: '#b7791f' }}>{t.noAudio}</span>
                )}
                <button type="button" className="btn-secondary-light" style={smallBtn} onClick={() => send(sit)}>
                  {sent === sit.id ? t.sent : t.send}
                </button>
              </div>
              <div style={{ fontSize: '13px', color: 'var(--color-ink)', marginTop: '6px' }}>“{sit.sample.text}”</div>
              {ko && sit.sample.text_ko && <div style={{ fontSize: '12px', color: 'var(--color-body)', marginTop: '2px' }}>{sit.sample.text_ko}</div>}
              {ko && <div style={{ fontSize: '12px', color: 'var(--color-muted)', marginTop: '4px' }}>{t.when}: {sit.when}</div>}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
