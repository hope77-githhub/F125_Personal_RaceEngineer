import React from 'react';
import SupportNotice from './SupportNotice';
import { gameNotice } from './GameNotice';

// The analysis screen before the game has sent anything since the app started: what has to be set in the game, and the
// one thing that is wrong if we know it. It gives way to the dashboard by itself with the first packet.

const TEXT = {
  ko: {
    title: '게임을 기다리고 있어요',
    lead: '게임이 데이터를 보내기 시작하면 이 화면이 저절로 분석 화면으로 바뀌어요.',
    steps: ['게임에서 설정의 텔레메트리 메뉴를 여세요.', '설정 값을 표와 똑같이 맞추세요.', '세션에 들어가서 주행을 시작하세요.'],
    settings: '게임의 텔레메트리 설정',
  },
  en: {
    title: 'Waiting for the game',
    lead: 'As soon as the game sends data, this screen turns into the analysis by itself.',
    steps: ['Open the telemetry menu in the game settings.', 'Set the same values as in the table.', 'Enter a session and start driving.'],
    settings: 'Telemetry settings in the game',
  },
};

export default function WaitingForGame({ game, port, rate, language }) {
  const t = TEXT[language === 'en' ? 'en' : 'ko'];
  const problem = gameNotice(game, port, language, true);
  const settings = [
    ['UDP Telemetry', 'On'], ['UDP Broadcast Mode', 'Off'], ['UDP IP Address', '127.0.0.1'],
    ['UDP Port', port, game?.udp_error], ['UDP Send Rate', `${rate}Hz`], ['UDP Format', '2026', game?.format],
  ];
  return (
    <main className="waiting">
      {problem && <div className="waiting-problem" role="alert"><strong>{problem[0]}</strong> {problem[1]}</div>}
      <div className="waiting-main">
        <div>
          <h1 className="waiting-title">{t.title}</h1>
          <p className="waiting-lead">{t.lead}</p>
          <ol className="waiting-steps">{t.steps.map((step) => <li key={step}>{step}</li>)}</ol>
        </div>
        <div className="waiting-settings">
          <h2 className="waiting-settings-title">{t.settings}</h2>
          <dl>
            {settings.map(([name, value, wrong]) => (
              <div key={name} className={wrong ? 'is-wrong' : ''}><dt>{name}</dt><dd>{value}</dd></div>
            ))}
          </dl>
        </div>
      </div>
      <SupportNotice language={language} />
    </main>
  );
}
