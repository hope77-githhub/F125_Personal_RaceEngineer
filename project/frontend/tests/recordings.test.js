import test from 'node:test';
import assert from 'node:assert/strict';
import { dayText, overLimitMb, replayOf, sizeText } from '../src/recordings.js';

test('sizes read as MB below a thousand and as GB above', () => {
  assert.equal(sizeText(409.2), '409 MB');
  assert.equal(sizeText(2113), '2.1 GB');
  assert.equal(sizeText(0.04), '0 MB');
  assert.equal(sizeText(undefined), '0 MB');
  assert.equal(sizeText(999.6), '1.0 GB');
});

test('a lower limit costs what is over it, nothing when it fits', () => {
  assert.equal(overLimitMb(2113, 5), 0);
  assert.equal(overLimitMb(2113, 2), 65);
  assert.equal(overLimitMb(undefined, 2), 0);
});

test('the day comes from the recorder clock; a test clock gives none', () => {
  assert.match(dayText(1795967804), /^(11\/(29|30)|12\/1)$/);      // 30 November 2026, a day either way by time zone
  assert.equal(dayText(1.0), '');
  assert.equal(dayText(null), '');
});

test('only sessions the replay picker lists can be watched', () => {
  const circuits = [{ id: 'circuit_Monza', sessions: [{ uid: '1' }] }];
  assert.equal(replayOf({ circuit: 'circuit_Monza', uid: '1' }, circuits), true);
  assert.equal(replayOf({ circuit: 'circuit_Monza', uid: '2' }, circuits), false);
  assert.equal(replayOf({ circuit: 'circuit_Spa', uid: '1' }, circuits), false);
  assert.equal(replayOf({ circuit: 'circuit_Spa', uid: '1' }, undefined), false);
});
