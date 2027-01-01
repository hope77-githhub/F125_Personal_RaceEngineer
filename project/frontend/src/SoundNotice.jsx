import React, { useEffect, useState } from 'react';

// Browsers keep a page silent until it has been clicked once. The start screen's button is such a click; opened
// straight on the analysis screen, the radio would stay mute without a word. Gone with the first click or key.

const TEXT = {
  ko: '무전 소리를 들으려면 이 화면을 한 번 클릭해 주세요. 브라우저는 클릭하기 전까지 소리를 내지 않아요.',
  en: 'Click this page once to hear the radio. Browsers play no sound before the first click.',
};

export default function SoundNotice({ audio, language }) {
  const [blocked, setBlocked] = useState(false);

  useEffect(() => {
    const ctx = audio();
    if (!ctx || ctx.state !== 'suspended') return undefined;
    const check = () => setBlocked(ctx.state === 'suspended');
    const unlock = () => ctx.resume().then(check).catch(() => {});
    // a browser that allows sound starts a new context a moment later
    const timer = setTimeout(check, 300);
    ctx.addEventListener('statechange', check);
    window.addEventListener('pointerdown', unlock);
    window.addEventListener('keydown', unlock);
    return () => {
      clearTimeout(timer);
      ctx.removeEventListener('statechange', check);
      window.removeEventListener('pointerdown', unlock);
      window.removeEventListener('keydown', unlock);
    };
  }, [audio]);

  return blocked ? <div className="game-notice is-alert" role="status">{TEXT[language === 'en' ? 'en' : 'ko']}</div> : null;
}
