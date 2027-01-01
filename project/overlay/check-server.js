// Checks the parts of server.js that need neither the game nor an open port: the tower code made from a driver's
// name in any script, the length of a radio line, who may change the overlay (this PC's own pages and programs),
// a request that throws, a layout file that cannot be written.
'use strict';
const assert = require('assert');
const fs = require('fs');
const { EventEmitter } = require('events');
// Nothing here may touch the player's saved layout: every write is refused - which is also one of the checks.
let writes = 0;
fs.writeFileSync = () => { writes++; throw Object.assign(new Error('EPERM: operation not permitted'), { code: 'EPERM' }); };
const { state, handlePacket, updateRadio, updateHaloLayout, updateHudScale, updateHudOffset, ownRequest, handleRequest } = require('./server');

// ---- names
function participants(names) {
  const b = Buffer.alloc(29 + 1 + 24 * 60);
  b.writeUInt16LE(2026, 0); b.writeUInt8(4, 6); b.writeBigUInt64LE(1n, 7);
  b.writeUInt8(names.length, 29);
  names.forEach((n, i) => (Buffer.isBuffer(n) ? n : Buffer.from(n, 'utf8')).copy(b, 30 + i * 60 + 10, 0, 32));   // the game cuts a name at 32 bytes
  handlePacket(b);
}
const NAMES = [
  ['Alves', 'Alves', 'ALV'],
  ['Sergio P\u00e9rez', 'Sergio P\u00e9rez', 'PER'],
  ['H\u00fclkenberg', 'H\u00fclkenberg', 'HUL'],
  ['\uac00\ub098\ub2e4\ub77c', '\uac00\ub098\ub2e4\ub77c', '\uac00\ub098\ub2e4'],                       // Hangul: whole syllables
  ['\ud83c\udfce\ud83d\udd25\ud83d\udca8\ud83c\udfc1', '\ud83c\udfce\ud83d\udd25\ud83d\udca8\ud83c\udfc1', '\ud83c\udfce\ud83d\udd25\ud83d\udca8'],   // 4 emoji: 3 whole ones
  ['\uac00'.repeat(11), '\uac00'.repeat(10), '\uac00\uac00\uac00'],                                   // 33 bytes: cut inside the last letter
  ['Maxx ' + '\ud83d\udd25'.repeat(7), 'Maxx ' + '\ud83d\udd25'.repeat(6), '\ud83d\udd25'.repeat(3)],  // cut inside an emoji
  ['', '', 'C08'],                                                                                    // no name: the car's number
  [Buffer.from([0xea, 0xb0]), '', 'C09'],                                                             // nothing but a cut letter
];
participants(NAMES.map(n => n[0]));
NAMES.forEach(([, name, code], i) => {
  const c = state.cars[i];
  assert.strictEqual(c.name, name, `car ${i}: name`);
  assert.strictEqual(c.code, code, `car ${i} (${name}): tower code`);
  assert(c.name.isWellFormed() && c.code.isWellFormed() && !/\ufffd/.test(c.name + c.code), `car ${i}: half a letter is left in "${c.name}" / "${c.code}"`);
});
console.log('Names: the tower code is 3 whole letters in any script (accents dropped), a name cut at 32 bytes loses its broken end.');

// ---- radio
const line = 'That lap was zero point four seconds off your best. We lost the most time at turn seven on that lap. You were late on the brakes there.';
assert(updateRadio({ action: 'start', id: 'a', text: line }));
assert.strictEqual(state.radio.text, line, 'a normal radio line was changed');
const long = Array.from({ length: 80 }, (_, i) => 'word' + i).join(' ');       // 549 letters
assert(updateRadio({ action: 'start', id: 'b', text: long }));
const shown = state.radio.text, kept = shown.slice(0, -1);
assert(shown.endsWith('\u2026') && kept.length <= 240 && kept.length > 220, 'a long radio line is not cut at about 240 letters: ' + shown.length);
assert(long.startsWith(kept) && long[kept.length] === ' ', 'a long radio line is cut inside a word');
assert.strictEqual(state.radio.speakUntil - state.radio.speakFrom, long.slice(0, 400).split(' ').length * 380, 'the card must stay for the whole spoken line');
assert(updateRadio({ action: 'start', id: 'c', text: 'x'.repeat(300) }));
assert.strictEqual(state.radio.text, 'x'.repeat(240) + '\u2026');
console.log('Radio: a line longer than the card is cut at a whole word near 240 letters; the card still stays for the whole voice.');

// ---- who may change the overlay
const OWN = '127.0.0.1:8090';
assert(ownRequest({ host: OWN }), 'the web app backend and the overlay window (no Origin) were refused');
assert(ownRequest({ host: OWN, origin: 'http://127.0.0.1:8090' }), 'the overlay\'s own pages were refused');
assert(ownRequest({ host: 'localhost:8090', origin: 'http://localhost:8090' }) && ownRequest({ host: 'localhost' }));
assert(ownRequest({ host: '[::1]:8090', origin: 'http://[::1]:8090' }));
assert(!ownRequest({ host: OWN, origin: 'https://example.com' }), 'a web site may change the overlay');
assert(!ownRequest({ host: OWN, origin: 'http://127.0.0.1:8080' }), 'another local page may change the overlay');
assert(!ownRequest({ host: OWN, origin: 'null' }), 'a sandboxed page or a local file may change the overlay');
assert(!ownRequest({ host: 'evil.example:8090' }) && !ownRequest({ host: 'evil.example:8090', origin: 'http://evil.example:8090' }), 'DNS rebinding');
assert(!ownRequest({ host: '127.0.0.1.evil.example:8090' }) && !ownRequest({}) && !ownRequest(undefined));

// the request handler itself, without a socket
function request(method, url, headers, body) {
  const req = Object.assign(new EventEmitter(), { method, url, headers, destroy() { req.destroyed = true; } });
  const res = { status: 0, body: '', headersSent: false,
    writeHead(code) { this.status = code; this.headersSent = true; }, write() {}, end(text) { this.body = String(text || ''); } };
  handleRequest(req, res);
  if (body !== undefined && !req.destroyed) { req.emit('data', body); if (!req.destroyed) req.emit('end'); }
  return Object.assign(res, { destroyed: !!req.destroyed });
}
const post = (url, action, headers = { host: OWN, origin: 'http://' + OWN }) => request('POST', url, headers, typeof action === 'string' ? action : JSON.stringify(action));
const before = JSON.stringify(state.ui);
for (const headers of [{ host: OWN, origin: 'https://example.com' }, { host: 'evil.example:8090' }]) {
  for (const [url, action] of [['/api/ui', { toggle: 'edit' }], ['/api/ui', { toggle: 'all' }], ['/api/halo-layout', { team: 'default', x: 20 }],
    ['/api/scale', { component: 'tower', scale: 3 }], ['/api/offset', { component: 'tower', dx: 50, dy: 50 }],
    ['/api/radio', { action: 'start', id: 'x', text: 'from a web site' }], ['/api/error', 'from a web site']]) {
    assert.strictEqual(post(url, action, headers).status, 403, `${url} accepted a request from ${headers.origin || headers.host}`);
  }
}
assert.strictEqual(JSON.stringify(state.ui), before, 'a refused request changed the HUD switches');
assert(state.radio.text !== 'from a web site' && writes === 0);
assert.strictEqual(post('/api/ui', { toast: 'hello' }).status, 200);
assert.strictEqual(post('/api/ui', { toast: 'hello' }, { host: OWN }).status, 200);
const logged = [], realError = console.error;
console.error = (text) => logged.push(String(text));
assert.strictEqual(post('/api/error', 'TypeError: x is undefined').status, 204, 'the page\'s error report (no Content-Type) was refused');
assert(logged.some(t => t.includes('TypeError: x is undefined')), 'a page error does not reach the bug log');
console.log('Requests: only this PC\'s own pages and programs may change the overlay (403 for a web site, another local page, a foreign Host).');

// a Korean radio line arrives JSON-escaped, 6 bytes a letter
const escaped = JSON.stringify({ action: 'start', id: 'k', text: '\uac00\ub098 '.repeat(130), driver: '\ub2e4'.repeat(160) })
  .replace(/[^\x00-\x7f]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
assert(escaped.length > 2048 && escaped.length < 8192);
assert.strictEqual(post('/api/radio', escaped).status, 200, 'a long radio line in Korean was refused (' + escaped.length + ' bytes)');
assert(state.radio.text.startsWith('\uac00\ub098 \uac00\ub098') && state.radio.driver.length === 160);
assert(post('/api/radio', 'x'.repeat(9000)).destroyed, 'a body of any size is read');

// ---- a request that throws must not stop the server
for (const url of ['/local-assets/%', '/local-assets/%E0%A4%A', '/local-assets/a%00.png']) {
  let res;
  assert.doesNotThrow(() => { res = request('GET', url, { host: OWN }); }, `GET ${url} stops the server`);
  assert.strictEqual(res.status, 400, `GET ${url}`);
}
assert.strictEqual(request('GET', '/state', { host: OWN }).status, 200);
let first = true;
const req = Object.assign(new EventEmitter(), { method: 'GET', url: '/state', headers: { host: OWN } });
const res = { status: 0, headersSent: false, end() {},
  writeHead(code) { if (first) { first = false; throw new Error('boom'); } this.status = code; this.headersSent = true; } };
assert.doesNotThrow(() => handleRequest(req, res));
console.error = realError;
assert.strictEqual(res.status, 500);
assert(logged.some(t => t.includes('boom')), 'an unexpected error is not reported');
console.log('Requests: a path that cannot be decoded answers 400, any other error 500; the server keeps running.');

// ---- a layout file that cannot be written (read-only, locked): the change still applies, nothing throws
const saved = writes;
assert.strictEqual(updateHaloLayout({ team: 'default', x: 51, y: 57, scale: 1.1 }), true);
assert.deepStrictEqual([state.haloLayouts.default.x, state.haloLayouts.default.y, state.haloLayouts.default.scale], [51, 57, 1.1]);
assert.strictEqual(updateHudScale({ component: 'tower', scale: 1.2 }), true);
assert.strictEqual(state.hudScales.tower, 1.2);
assert.strictEqual(updateHudOffset({ component: 'tower', dx: 1.5, dy: -2 }), true);
assert.deepStrictEqual(state.hudOffsets.tower, { dx: 1.5, dy: -2 });
assert.strictEqual(post('/api/halo-layout', { team: 'default', x: 58, y: 58, scale: 1 }).status, 200);
assert.strictEqual(writes, saved + 4, 'the changes were not saved at all');
console.log('Saving: a layout file that cannot be written does not stop the overlay; the change holds until it closes.');
process.exit(0);
