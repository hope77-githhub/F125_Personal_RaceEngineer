// Errors of the page go to the app's bug log (backend/bug_log.py), the file a user sends when something goes wrong.
import { API } from './api';

const MAX_PER_PAGE = 20;
const sent = new Set();

export function reportBug(where, error, more = '') {
  const message = String((error && error.message) || error);
  const stack = `${(error && error.stack) || ''}${more}\n${navigator.userAgent}, window ${window.innerWidth}x${window.innerHeight}`;
  if (sent.size >= MAX_PER_PAGE || sent.has(where + message)) return;
  sent.add(where + message);
  fetch(`${API}/api/bug`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ where, message, stack }),
  }).catch(() => {});
}

export function watchForBugs() {
  window.addEventListener('error', (e) => reportBug('page', e.error || e.message));
  window.addEventListener('unhandledrejection', (e) => reportBug('promise', e.reason));
}
