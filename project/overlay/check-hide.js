// Checks when the overlay leaves the screen and comes back: no data, menus, pause, garage and pit lane, the end of
// the race, a new session. Feeds server.js packets in the 2026 layout; no game, no window.
'use strict';
const assert = require('assert');
const realNow = Date.now;
let clock = realNow();
Date.now = () => clock;
const { state, handlePacket, refreshLink, updateUi } = require('./server');

const CARS = 24, ME = 3;
let uid = 1n, sessionTime = 0;
function packet(id, size) {
  const b = Buffer.alloc(size);
  b.writeUInt16LE(2026, 0); b.writeUInt8(id, 6); b.writeBigUInt64LE(uid, 7);
  b.writeFloatLE(sessionTime, 15); b.writeUInt8(ME, 27);
  return b;
}
function session({ type = 15, paused = 0, spectating = 0, viewed = ME, safetyCar = 0 } = {}) {
  const b = packet(1, 926);
  b.writeUInt8(30, 32); b.writeUInt16LE(5000, 33); b.writeUInt8(type, 35); b.writeInt8(4, 36); b.writeUInt16LE(600, 38);
  b.writeUInt8(paused, 43); b.writeUInt8(spectating, 44); b.writeUInt8(viewed, 45); b.writeUInt8(safetyCar, 153);
  handlePacket(b);
}
function laps({ status = 4, result = 2, pit = 0, others = 2, lap = 5 } = {}) {
  const b = packet(2, 29 + CARS * 57 + 2);
  for (let i = 0; i < 22; i++) {
    const o = 29 + i * 57;
    b.writeUInt8(i + 1, o + 32); b.writeUInt8(lap, o + 33);
    b.writeUInt8(i === ME ? pit : 0, o + 34);
    b.writeUInt8(i === ME ? status : 4, o + 44); b.writeUInt8(i === ME ? result : others, o + 45);
  }
  handlePacket(b);
}
function participants(prefix = 'DRIVER') {
  const b = packet(4, 29 + 1 + CARS * 60);
  b.writeUInt8(22, 29);
  for (let i = 0; i < 22; i++) b.write(`${prefix} ${String.fromCharCode(65 + i).repeat(3)}`, 30 + i * 60 + 10, 'latin1');
  handlePacket(b);
}
function event(code) { const b = packet(3, 45); b.write(code, 29, 'ascii'); handlePacket(b); }
function classification() { handlePacket(packet(8, 1134)); }
const wait = (ms) => { clock += ms; sessionTime += ms / 1000; };
const why = () => { refreshLink(); return state.hide; };
const on = (what) => assert.strictEqual(why(), '', `${what}: the overlay should be on the screen, hidden: ${state.hide}`);
const off = (reason, what) => assert.strictEqual(why(), reason, `${what}: expected hidden (${reason}), got "${state.hide}"`);
function newSession(type, lapState) { uid += 1n; sessionTime = 0; event('SSTA'); session({ type }); participants(); laps(lapState); }

// ---- no data
off('no data', 'app started without the game');
session(); laps(); off('no data', 'the names of the drivers are not here yet');
participants(); on('driving');
wait(1500); on('packets missing for 1.5 s'); laps(); on('packets are back');
wait(3100); off('no data', 'game closed or crashed'); laps(); on('the game sends again');
console.log('No data: hidden until the session, the cars and their names are known, and 3 s after the last packet.');

// ---- start, safety car, pause
session({ safetyCar: 3 }); laps({ lap: 1 }); on('formation lap');
session({ safetyCar: 1 }); on('safety car'); session({ safetyCar: 2 }); on('virtual safety car');
event('RDFL'); on('red flag'); session();
session({ paused: 1 }); off('paused', 'pause'); session(); on('resume');
console.log('Race: on the screen from the formation lap on, also under a safety car; off while paused.');

// ---- practice and qualifying: garage and pit lane
for (const type of [1, 2, 3, 4, 5, 6, 7, 8, 9, 18]) {
  newSession(type, { status: 0, pit: 2 }); off('box', `type ${type}: in the garage`);
  laps({ status: 3, pit: 1 }); off('box', `type ${type}: pit lane on the way out`);
  laps({ status: 3 }); on(`type ${type}: out lap`);
  laps({ status: 1 }); on(`type ${type}: flying lap`);
  laps({ status: 2 }); on(`type ${type}: in lap`);
  laps({ status: 2, pit: 1 }); off('box', `type ${type}: pit entry`);
  laps({ status: 0, pit: 2 }); off('box', `type ${type}: back in the garage`);
  laps({ status: 3 }); on(`type ${type}: out again`);
}
newSession(15); laps({ pit: 1 }); off('box', 'race pit stop'); laps({ pit: 2 }); off('box', 'race pit box'); laps(); on('after the stop');
console.log('Practice, qualifying, time trial: off from the pit entry, on again once the car has left the pit lane.');

// ---- the race is over
for (const [result, what] of [[3, 'finished'], [4, 'did not finish'], [5, 'disqualified'], [6, 'not classified'], [7, 'retired']]) {
  newSession(15); on('racing');
  laps({ result }); off('finished', `${what}, the others are still racing`);
  session({ spectating: 1, viewed: 7 }); laps({ result }); off('finished', `${what}, watching the others`);
}
newSession(15); laps({ result: 7 }); off('finished', 'terminal damage'); event('FLBK'); laps({ result: 2 }); on('flashback to before the crash');
newSession(15); event('SEND'); off('finished', 'session end event'); laps(); session(); off('finished', 'packets go on behind the results screen');
newSession(15); on('a new race after the last one');
classification(); off('finished', 'final classification'); laps(); off('finished', 'results screen');
event('SSTA'); laps(); on('restarted: session start event');
sessionTime = 900; event('SEND'); off('finished', 'over again'); sessionTime = 0.5; laps(); on('restarted: the session clock began again');
newSession(6, { status: 1 }); on('qualifying'); event('SEND'); off('finished', 'qualifying is over'); newSession(7, { status: 3 }); on('the next part of qualifying');
console.log('Race over: off when your race ends (finish, retirement, disqualification) or the session does, on again with the next one.');

// ---- watching a race without driving in it
uid += 1n; sessionTime = 0; session({ spectating: 1, viewed: 7 }); participants(); laps({ result: 7 }); on('spectating only');
console.log('Spectating a race you do not drive in: on the screen, following the car you watch.');

// ---- nothing of the last session is left over
newSession(15); session({ safetyCar: 1 }); event('RDFL');
uid += 1n; sessionTime = 0; laps({ lap: 1 });
refreshLink();
assert.strictEqual(state.hide, 'no data', 'a new session showed the cars of the last one');
assert.strictEqual(state.cars[0].name, '', 'a driver of the last session is still listed');
assert.strictEqual(state.safetyCar, 0); assert.strictEqual(state.redFlag, false); assert.strictEqual(state.cars[5].tyreAge, 0);
session(); participants('NEW'); on('new session complete'); assert.strictEqual(state.cars[0].code, 'AAA');
uid += 1n; laps(); wait(3000); laps(); wait(3100); laps(); on('a game that never sends the names is still shown after 6 s');
console.log('New session: nothing of the last one is drawn.');

// ---- switches and edit mode
const ui = (action) => assert(updateUi(action));
newSession(1, { status: 0, pit: 2 });
off('box', 'garage'); ui({ toggle: 'boxHide' }); on('box switch off'); ui({ toggle: 'boxHide' });
ui({ toggle: 'edit' }); on('edit mode in the garage'); wait(10000); on('edit mode without the game'); ui({ toggle: 'edit' }); off('no data', 'edit mode closed');
newSession(15); ui({ toggle: 'all' }); off('off', 'HUD switched off'); ui({ toggle: 'all' }); on('HUD switched on');
console.log('The switches and edit mode still decide.');
process.exit(0);
