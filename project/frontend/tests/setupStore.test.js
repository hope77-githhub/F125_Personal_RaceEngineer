// The UDP port field of the start screen (src/setupStore.js). Run: npm test
import test from 'node:test';
import assert from 'node:assert/strict';
import { readPort } from '../src/setupStore.js';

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
