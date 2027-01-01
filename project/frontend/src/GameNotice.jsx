import React from 'react';

// Why there is no live data, and what to do about it. `game` comes with every live message of the backend
// (main.game_status): live = the game is sending now, format = it sends a UDP format the app does not read,
// udp_error = another program holds the UDP port.

const TEXT = {
  ko: {
    format: (f) => [`게임이 보내는 UDP 포맷(${f})은 이 앱이 읽을 수 없어요.`, '게임 설정의 텔레메트리에서 UDP Format을 2026으로 바꿔 주세요.'],
    port: (p) => [`다른 프로그램이 UDP 포트(${p})를 쓰고 있어서 게임 데이터를 받을 수 없어요.`, '다른 텔레메트리 앱을 닫으면 몇 초 안에 저절로 연결돼요.'],
    idle: (p) => ['지금 게임에서 오는 데이터가 없어요. 화면의 숫자는 마지막으로 받은 기록이에요.', `게임 설정에서 UDP 텔레메트리를 켜고(포트 ${p}) 세션을 시작하세요.`],
  },
  en: {
    format: (f) => [`The game is sending UDP format ${f}, which this app cannot read.`, 'Set UDP Format to 2026 in the game\'s telemetry settings.'],
    port: (p) => [`Another program is using port ${p}, so no game data can arrive.`, 'Close the other telemetry app and this one connects by itself in a few seconds.'],
    idle: (p) => ['No data is coming from the game. The numbers on screen are the last ones received.', `Turn on UDP telemetry in the game settings (port ${p}) and start a session.`],
  },
};

// [what is wrong, what to do]; null while the game is sending. `known`: only when the reason is known.
export function gameNotice(game, port, language, known = false) {
  const t = TEXT[language === 'en' ? 'en' : 'ko'];
  if (!game || game.live) return null;
  if (game.udp_error) return t.port(game.udp_error);
  if (game.format) return t.format(game.format);
  return known ? null : t.idle(port);
}

export default function GameNotice({ game, port, language }) {
  const text = gameNotice(game, port, language);
  if (!text) return null;
  return (
    <div className={`game-notice ${game.udp_error || game.format ? 'is-alert' : ''}`} role="status">
      <strong>{text[0]}</strong> {text[1]}
    </div>
  );
}
