import React, { useEffect, useRef, useState } from 'react';
import { API } from './api';

// The coffee support notice: under the start button, and on the dashboard (bar) as long as the game sends nothing, so
// before and after driving, never during it. The account number is typed into project/support.txt, which is not in the
// repository; without it there is no notice. Korean screen only: the text and the bank are Korean.

// One press copies the digits (banking apps take them without the dashes). The clipboard API exists only on
// localhost and https, so a page opened from another device (--host) copies the old way, through a text field.
async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (_) { /* no clipboard API here, or the browser refused it */ }
  const field = document.createElement('textarea');
  field.value = text;
  field.readOnly = true;
  field.style.cssText = 'position:fixed;top:0;opacity:0';
  document.body.appendChild(field);
  field.select();
  let done = false;
  try { done = document.execCommand('copy'); } catch (_) { /* not supported either */ }
  field.remove();
  return done;
}

const LABEL = { idle: '복사', done: '복사했어요', failed: 'Ctrl+C로 복사' };

export default function SupportNotice({ language, bar = false }) {
  const [account, setAccount] = useState('');
  const [state, setState] = useState('idle');
  const numberRef = useRef(null);
  const timerRef = useRef(null);

  useEffect(() => {
    fetch(`${API}/api/support`).then((r) => r.json()).then((d) => setAccount(d.account || '')).catch(() => {});
    return () => clearTimeout(timerRef.current);
  }, []);

  if (!account || language !== 'ko') return null;

  const copy = async () => {
    const done = await copyText(account.replace(/[\s-]/g, ''));
    if (!done) window.getSelection().selectAllChildren(numberRef.current);     // ready for Ctrl+C
    setState(done ? 'done' : 'failed');
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => setState('idle'), 2500);
  };

  return (
    <aside className={`support ${bar ? 'is-bar' : ''}`} aria-label="커피 후원">
      <p className="support-text">
        앱을 재밌게 사용해주셨다면
        <strong>커피 후원 부탁드립니다</strong>
      </p>
      <button type="button" className={`support-copy is-${state}`} onClick={copy}>
        <span className="support-account">
          토스뱅크 <span ref={numberRef} className="mono-num">{account}</span>
        </span>
        <span className="support-label" aria-live="polite">{LABEL[state]}</span>
      </button>
    </aside>
  );
}
