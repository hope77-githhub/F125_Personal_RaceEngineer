// The page is the app's window: closing it ends the app. Every page holds a connection while it is open and says
// goodbye when it is closed (backend/presence.py decides; a reload says goodbye too and is back in a moment).
import { API, WS_API } from './api';

const id = Math.random().toString(36).slice(2);

function connect() {
  const ws = new WebSocket(`${WS_API}/ws/page?id=${id}`);
  ws.onclose = () => setTimeout(connect, 2000);
}

export function startPresence() {
  connect();
  // sendBeacon is delivered even though the page is already gone
  window.addEventListener('pagehide', () => navigator.sendBeacon(`${API}/api/page/closed?id=${id}`));
}
