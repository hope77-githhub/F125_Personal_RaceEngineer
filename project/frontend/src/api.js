// Address of the app server: the one that served this page, on whatever port it was started (--port), also from
// another device when it was started with --host 0.0.0.0. Only the Vite dev server (:5173, :5174) is a separate
// program; there the app server is the one on :8080.

const isDevServer = ['5173', '5174'].includes(window.location.port);

export const API = isDevServer ? 'http://localhost:8080' : window.location.origin;
export const WS_API = API.replace(/^http/, 'ws');
