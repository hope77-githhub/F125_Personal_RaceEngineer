import React, { useEffect, useRef, useState } from 'react';
import { API } from './api';
import { Help, Switch } from './ui';
import { plural } from './words';
import { dayText, overLimitMb, replayOf, sizeText } from './recordings';

// The "Keep recordings" row of the start screen: the switch, the size limit, and the list of what is on disk, where
// one session can be opened as a replay or removed. The rules live in backend/state_mgmt/recordings.py:
// off = a recording goes when its session ends; on = kept up to the limit, the oldest removed first; a race that
// starts removes practice and qualifying recordings. A change that removes recordings asks first.
const TEXT = {
  ko: {
    name: '녹화 저장', on: '리플레이로 다시 볼 수 있어요', off: '세션이 끝나면 지워져요', help: '도움말',
    detail: '주행 1분에 약 45MB를 써요. 한도를 넘으면 오래된 녹화부터, 레이스를 시작하면 연습·예선 녹화가 지워져요.',
    limit: '용량 한도', list: '녹화 목록', none: '녹화가 없어요', loading: '불러오는 중…',
    laps: (n) => `${n}랩`, watch: '보기', remove: '삭제', sure: '지울까요?', cancel: '취소',
    recording: '녹화 중', in_use: '재생 중이라 지울 수 없어요', busy: '잠시 뒤 다시 눌러 주세요',
    disk: '디스크 공간이 부족해요', failed: '지우지 못했어요', unread: '목록을 불러오지 못했어요', again: '다시',
    offAsk: (size) => `앱을 닫으면 녹화 ${size}가 지워져요`, offYes: '끄기',
    limitAsk: (size) => `오래된 녹화 ${size}가 지워져요`, limitYes: '변경',
  },
  en: {
    name: 'Keep recordings', on: 'Sessions can be replayed later', off: 'Deleted when the session ends', help: 'Help',
    detail: 'About 45 MB per minute of driving. Over the limit the oldest recordings go first; a race that starts removes practice and qualifying recordings.',
    limit: 'Size limit', list: 'Recordings', none: 'No recordings', loading: 'Loading…',
    laps: (n) => plural(n, 'lap'), watch: 'Watch', remove: 'Delete', sure: 'Delete?', cancel: 'Cancel',
    recording: 'Recording', in_use: 'A replay is using it', busy: 'Try again in a moment',
    disk: 'The disk is full', failed: 'Could not delete it', unread: 'Could not load the list', again: 'Retry',
    offAsk: (size) => `Closing the app deletes ${size} of recordings`, offYes: 'Turn off',
    limitAsk: (size) => `The oldest ${size} of recordings will be deleted`, limitYes: 'Change',
  },
};

const REFUSED = ['recording', 'in_use', 'busy', 'disk'];       // why the backend did not remove a session
const json = (res) => (res.ok ? res.json() : null);
const keyOf = (row) => `${row.circuit}/${row.uid}`;

// circuits: what the replay picker lists (/api/replays). onWatch(row): open that session in the picker.
// onChanged(): recordings were removed, the picker's list is stale.
export default function RecordingsPanel({ language, circuits, onWatch, onChanged }) {
  const t = TEXT[language] || TEXT.en;
  const [rec, setRec] = useState(null);       // /api/recordings; null when the backend has none
  const [rows, setRows] = useState(null);     // /api/recordings/sessions; null until the list is opened
  const [unread, setUnread] = useState(false);       // the list could not be loaded
  const [busy, setBusy] = useState(false);    // a change is on its way: removing gigabytes takes a few seconds
  const [open, setOpen] = useState(false);
  const [ask, setAsk] = useState(null);       // { text, yes, body }: a change that removes recordings, not sent yet
  const [sure, setSure] = useState(null);     // the row whose delete button was pressed once
  const [refused, setRefused] = useState(null);      // { key, why }
  const listButton = useRef(null);

  const loadRows = () => {
    setUnread(false);
    return fetch(`${API}/api/recordings/sessions`)
      .then(json)
      .then((d) => (d ? setRows(d.sessions) : setUnread(true)))
      .catch(() => setUnread(true));
  };
  useEffect(() => {
    fetch(`${API}/api/recordings`).then(json).then((d) => d && setRec(d)).catch(() => {});
  }, []);
  if (!rec) return null;

  const send = (body) => {
    setAsk(null);
    setBusy(true);
    fetch(`${API}/api/recordings`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
      .then(json)
      .then((d) => {
        if (!d) return;
        setRec(d);
        if (d.total_mb === rec.total_mb) return;
        onChanged();
        if (rows) loadRows();
      })
      .catch(() => {})
      .finally(() => setBusy(false));
  };
  const setKeep = (keep) => {
    const over = overLimitMb(rec.total_mb, rec.limit_gb);
    if (!keep && rec.total_mb >= 1) setAsk({ text: t.offAsk(sizeText(rec.total_mb)), yes: t.offYes, body: { keep } });
    else if (keep && over >= 1) setAsk({ text: t.limitAsk(sizeText(over)), yes: t.name, body: { keep } });
    else send({ keep });
  };
  const setLimit = (gb) => {
    const over = overLimitMb(rec.total_mb, gb);
    if (rec.keep && over >= 1) setAsk({ text: t.limitAsk(sizeText(over)), yes: t.limitYes, body: { limit_gb: gb } });
    else send({ limit_gb: gb });
  };
  const toggleList = () => {
    if (!open) loadRows();
    setOpen(!open);
    setSure(null);
    setRefused(null);
  };
  const remove = (row) => {
    setSure(null);
    setRefused(null);
    setBusy(true);
    if (listButton.current) listButton.current.focus();     // the pressed button goes away
    fetch(`${API}/api/recordings/${row.circuit}/${row.uid}`, { method: 'DELETE' })
      .then((res) => res.json().then((d) => ({ ok: res.ok, d })))
      .then(({ ok, d }) => {
        if (ok) {
          setRec(d);
          onChanged();
        } else {
          setRefused({ key: keyOf(row), why: REFUSED.includes(d.error) ? t[d.error] : t.failed });
        }
        return loadRows();
      })
      .catch(() => setRefused({ key: keyOf(row), why: t.failed }))
      .finally(() => setBusy(false));
  };

  return (
    <div className="setup-row rec-row" aria-busy={busy}>
      <div className="setup-row-text">
        <div className="setup-row-name">{t.name}<Help text={t.detail} label={t.help} /></div>
        <div className="setup-row-sub">{rec.keep ? t.on : t.off}</div>
      </div>
      <span className="setup-row-meta mono-num">{sizeText(rec.total_mb)}</span>
      {rec.keep && (
        <select
          value={rec.limit_gb}
          onChange={(e) => setLimit(Number(e.target.value))}
          className="cb-select setup-row-select"
          aria-label={t.limit}
          disabled={busy}
        >
          {(rec.limits_gb || [rec.limit_gb]).map((gb) => (
            <option key={gb} value={gb}>{gb} GB</option>
          ))}
        </select>
      )}
      <Switch on={rec.keep} onChange={setKeep} label={t.name} disabled={busy} />

      {ask && (
        <div className="rec-ask" role="alert">
          <span>{ask.text}</span>
          <button type="button" className="btn-secondary-light is-danger" onClick={() => send(ask.body)}>{ask.yes}</button>
          <button type="button" className="btn-secondary-light" onClick={() => setAsk(null)}>{t.cancel}</button>
        </div>
      )}

      {rec.total_mb >= 1 && (
        <div className="rec-more">
          <button
            type="button"
            ref={listButton}
            className="plain-button rec-toggle"
            aria-expanded={open}
            onClick={toggleList}
          >
            {t.list}<span aria-hidden="true" className={`rec-caret ${open ? 'is-open' : ''}`}>▾</span>
          </button>
          {open && (
            <ul className="rec-list">
              {unread && (
                <li className="rec-empty" role="alert">
                  {t.unread} <button type="button" className="plain-button rec-toggle" onClick={loadRows}>{t.again}</button>
                </li>
              )}
              {rows === null && !unread && <li className="rec-empty">{t.loading}</li>}
              {rows && rows.length === 0 && <li className="rec-empty">{t.none}</li>}
              {(rows || []).map((row) => {
                const key = keyOf(row);
                const day = dayText(row.first_ts);
                return (
                  <li key={key} className="rec-item">
                    <div className="rec-what">
                      <strong>{row.name.replace(/_/g, ' ')}</strong>
                      <span>{[row.label, row.laps > 0 && t.laps(row.laps)].filter(Boolean).join(' · ')}</span>
                    </div>
                    <span className="rec-size mono-num">{[sizeText(row.mb), day].filter(Boolean).join(' · ')}</span>
                    <div className="rec-actions">
                      {row.recording ? (
                        <span className="rec-live">{t.recording}</span>
                      ) : sure === key ? (
                        <>
                          {/* keys: new buttons, so the focus moves to the question instead of staying on a reused one */}
                          <button key="sure" type="button" className="btn-secondary-light is-danger" autoFocus onClick={() => remove(row)}>{t.sure}</button>
                          <button key="cancel" type="button" className="btn-secondary-light" onClick={() => setSure(null)}>{t.cancel}</button>
                        </>
                      ) : (
                        <>
                          {replayOf(row, circuits) && (
                            <button key="watch" type="button" className="btn-secondary-light" disabled={busy} onClick={() => onWatch(row)}>{t.watch}</button>
                          )}
                          <button
                            key="remove"
                            type="button"
                            className="btn-secondary-light"
                            disabled={busy}
                            aria-label={`${t.remove}: ${row.name} ${row.label}`}
                            onClick={() => { setSure(key); setRefused(null); }}
                          >
                            {t.remove}
                          </button>
                        </>
                      )}
                    </div>
                    {refused && refused.key === key && <div className="rec-refused" role="alert">{refused.why}</div>}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
