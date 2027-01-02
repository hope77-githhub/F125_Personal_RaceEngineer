// The UDP port field of the start screen (src/setupStore.js). Run: npm test
import test from 'node:test';
import assert from 'node:assert/strict';
import { loadSetup, readPort, saveSetup } from '../src/setupStore.js';

test('a whole number from 1 to 65535 is a port', () => {
  assert.equal(readPort('20777'), 20777);
  assert.equal(readPort(' 20777 '), 20777);
  assert.equal(readPort('1'), 1);
  assert.equal(readPort('65535'), 65535);
  assert.equal(readPort(20777), 20777);
});

test('anything else is not', () => {
  for (const typed of ['', ' ', '0', '65536', '207.7', '2e4', '-1', '+20777', '20777a', 'abc', null, undefined]) {
    assert.equal(readPort(typed), null, JSON.stringify(typed));
  }
});

// The start screen lists the other engineers as coming soon; none of them may come back from the browser's storage.
test('only the Red Bull engineer can be chosen', () => {
  const kept = new Map();
  globalThis.localStorage = { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, v) };
  try {
    kept.set('setup', JSON.stringify({ voice: 'bono', port: 20778 }));
    assert.equal(loadSetup().voice, 'redbull');
    assert.equal(loadSetup().port, 20778);          // the other choices are kept
    for (const voice of ['bono', 'adami', '', null]) assert.equal(saveSetup({ voice }).voice, 'redbull');
  } finally {
    delete globalThis.localStorage;
  }
});
