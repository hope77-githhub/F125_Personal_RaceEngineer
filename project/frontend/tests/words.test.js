// The gap beside a car in the standings and on the live page (src/words.js). Run: npm test
import test from 'node:test';
import assert from 'node:assert/strict';
import { aboutLaps, gapMs, gapText, plural } from '../src/words.js';

test('English counts: one is singular', () => {
  assert.equal(plural(1, 'car'), '1 car');
  assert.equal(plural(0, 'car'), '0 cars');
  assert.equal(plural(20, 'car'), '20 cars');
  assert.equal(plural(1, 'lap'), '1 lap');
  assert.equal(plural(2, 'box', 'boxes'), '2 boxes');
});

test('a lap count that was worked out: rounded down, and never "0 laps" while there is some of a lap left', () => {
  assert.equal(aboutLaps(3.9, 'en'), 'about 3 laps');
  assert.equal(aboutLaps(1.2, 'en'), 'about 1 lap');
  assert.equal(aboutLaps(0.4, 'en'), 'under 1 lap');
  assert.equal(aboutLaps(0, 'en'), 'about 0 laps');
  assert.equal(aboutLaps(3.9, 'ko'), '약 3랩');
  assert.equal(aboutLaps(0.4, 'ko'), '1랩 미만');
});

test('the leader', () => {
  assert.equal(gapText('Leader', 'ko'), '선두');
  assert.equal(gapText('Leader', 'en'), 'Leader');
});

test('a car without a usable gap shows a dash, not +0.000s', () => {
  for (const gap of ['-', '+0.000s', '', null, undefined, '---']) {
    assert.equal(gapMs(gap), 0);
    assert.equal(gapText(gap, 'ko'), '—');
  }
});

test('under a minute: seconds to a thousandth', () => {
  assert.equal(gapText('+12.345s', 'ko'), '+12.345s');
  assert.equal(gapText('+0.045s', 'en'), '+0.045s');
  assert.equal(gapText('+2.4s', 'en'), '+2.400s');
});

test('a minute or more: +M:SS.s', () => {
  assert.equal(gapMs('+1:15.300'), 75300);
  assert.equal(gapText('+1:15.300', 'ko'), '+1:15.3');
  assert.equal(gapText('+1:05.049', 'ko'), '+1:05.0');
  assert.equal(gapText('+1:59.960', 'ko'), '+2:00.0');     // rounds up into the next minute, never "+1:60.0"
  assert.equal(gapText('+12:03.500', 'en'), '+12:03.5');
});
